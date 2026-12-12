import pathlib
import re
import unittest

REPO = pathlib.Path(__file__).resolve().parents[1]
PREPARE = REPO / "scripts/prepare.sh"


class OafPackageSourceTest(unittest.TestCase):
    def setUp(self):
        self.text = PREPARE.read_text()

    def test_feed_cleanup_covers_open_app_filter_directory(self):
        # feed 包目录名是 open-app-filter，PKG_NAME 才是 appfilter。
        # 只按 appfilter 删除会漏掉旧版 6.x OAF，导致固件仍然装旧 oafd。
        self.assertIn("open-app-filter", self.text)
        for name in ("appfilter", "open-app-filter", "luci-app-oaf"):
            self.assertRegex(
                self.text,
                r"for name in[^\n]*" + re.escape(name),
                f"prepare.sh 未清理 feed 包 {name}",
            )

    def test_local_appfilter_version_is_r10(self):
        makefile = (REPO / "package/OpenAppFilter/open-app-filter/Makefile").read_text()
        self.assertIn("PKG_VERSION:=7.0.3", makefile)
        self.assertIn("PKG_RELEASE:=10", makefile)

    def test_appfilter_package_has_no_feature_bin(self):
        self.assertFalse(
            (REPO / "package/OpenAppFilter/open-app-filter/files/feature.bin").exists()
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
