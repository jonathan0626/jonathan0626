"""Offline contract tests for the public portfolio audit."""

import unittest

from check_gallery import OWNER, PAGES, audit, catalog

PROJECT = f"https://github.com/{OWNER}/project"
DEMO = f"https://{PAGES}/project/"
RELEASE = PROJECT + "/releases/tag/v2.0"
LATEST = PROJECT + "/releases/latest/download/desktop%20x64.zip"


class GalleryTests(unittest.TestCase):
    def setUp(self):
        self.repo = {"name": "project", "has_pages": True, "homepage": DEMO}
        self.release = {"html_url": RELEASE, "assets": [{"state": "uploaded", "size": 42}]}
        self.calls = []

    def fetch(self, path):
        self.calls.append(path)
        if path == f"/users/{OWNER}/repos?type=owner&per_page=100&page=1":
            return [self.repo]
        if path in (f"/repos/{OWNER}/project/releases/tags/v2.0",
                    f"/repos/{OWNER}/project/releases/latest"):
            return self.release
        self.fail(path)

    def visit(self, url):
        self.assertEqual(url, DEMO)
        self.calls.append(url)
        return True

    def test_deduplicates_targets_and_ignores_external_destinations(self):
        links = [PROJECT, PROJECT + "#guide", DEMO, DEMO, RELEASE, RELEASE,
                 "https://github.com/other/project", DEMO.replace(".io/", ".io.example/")]
        self.assertEqual(audit(links, self.fetch, self.visit), (1, 1, 1, []))
        self.assertEqual(len(self.calls), 3)

    def test_missing_project_or_empty_gallery_fails(self):
        for links in ([], [PROJECT + "-retired"], [PROJECT + "/other"]):
            self.assertTrue(audit(links, self.fetch, self.fail)[-1])

    def test_never_probes_a_mismatched_pages_target(self):
        for link in (DEMO.replace("project", "Project"), DEMO + "other/"):
            self.assertTrue(audit([link], self.fetch, self.fail)[-1])
        self.repo["homepage"] = "https://example.org"
        self.assertTrue(audit([DEMO], self.fetch, self.fail)[-1])
        self.repo.update(homepage=DEMO, has_pages=False)
        self.assertTrue(audit([DEMO], self.fetch, self.fail)[-1])

    def test_faults_are_reported_without_skipping_other_links(self):
        def offline(url):
            raise TimeoutError("timeout")

        for visit in (offline, lambda url: False):
            _, demos, releases, problems = audit([DEMO, RELEASE], self.fetch, visit)
            self.assertEqual((demos, releases, len(problems)), (0, 1, 1))
            self.assertIn(DEMO, problems[0])

    def test_incomplete_or_missing_assets_are_not_downloads(self):
        for assets in ([], [{"state": "starter", "size": 1}], [{"state": "uploaded", "size": 0}]):
            self.release["assets"] = assets
            self.assertTrue(audit([RELEASE], self.fetch, self.fail)[-1])

    def test_catalog_reads_past_first_page(self):
        pages = {1: [{"name": str(i)} for i in range(100)], 2: [self.repo]}
        self.assertIn("project", catalog(lambda path: pages[int(path.rsplit("=", 1)[1])]))

    def test_latest_download_matches_the_named_asset_without_downloading(self):
        self.release["assets"][0]["name"] = "desktop x64.zip"
        self.assertEqual(audit([LATEST, LATEST], self.fetch, self.fail), (1, 0, 1, []))
        self.assertEqual(self.calls.count(f"/repos/{OWNER}/project/releases/latest"), 1)

    def test_another_valid_asset_cannot_mask_a_broken_latest_download(self):
        other = {"name": "source.zip", "state": "uploaded", "size": 42}
        for state, size in [("uploaded", 0), ("starter", 42)]:
            self.release["assets"] = [other, {"name": "desktop x64.zip", "state": state, "size": size}]
            self.assertTrue(audit([LATEST], self.fetch, self.fail)[-1])
        self.release["assets"] = [other]
        self.assertTrue(audit([LATEST], self.fetch, self.fail)[-1])
        for suffix in ("/", "/other", "?x=1", "#guide"):
            self.assertTrue(audit([LATEST + suffix], self.fetch, self.fail)[-1])


if __name__ == "__main__":
    unittest.main()
