import pathlib
import unittest

REPO = pathlib.Path(__file__).resolve().parents[1]


class ModelConfigTest(unittest.TestCase):
    def setUp(self):
        self.prepare = (REPO / "scripts/prepare.sh").read_text()
        self.build = (REPO / "scripts/build.sh").read_text()

    def test_hg5382a_removes_qmodem_and_printer(self):
        self.assertIn('MODEL" = "hg5382a"', self.prepare)
        for token in ("qmodem", "sms-forwarder", "p910nd", "printer", "qfirehose"):
            self.assertIn(token, self.prepare)
        self.assertIn('SEED="$SEED_FILTERED"', self.prepare)
        self.assertIn("不应包含 QModem / 短信转发 / 打印服务器", self.prepare)

    def test_hg5382a_skips_qmodem_printer_overlay_files(self):
        # 仅有包过滤不够：p910nd 菜单、qmodem rpcd 修复、sms_forwarder 修复
        # 都是 prepare.sh 直接写进 rootfs files overlay 的，必须同样跳过。
        self.assertGreaterEqual(self.prepare.count('if [ "$MODEL" != "hg5382a" ]'), 3)
        self.assertIn('luci-app-p910nd.json', self.prepare)
        self.assertIn('95-qmodem-rpcd-cmds', self.prepare)
        self.assertIn('94-smsf-apitype', self.prepare)

    def test_qmodem_kconfig_suboptions_do_not_count_as_packages(self):
        # qmodem_INCLUDE_* 是包内 Kconfig 子选项，即使包未安装也可能默认 y，
        # HG5382A 的断言不能把这类 y 误判成“装了 QModem 包”。
        self.assertIn("qmodem([-_][a-z]", self.prepare)
        self.assertNotIn("CONFIG_PACKAGE_.*qmodem.*=y", self.prepare)

    def test_hg5382a_is_excluded_from_qmodem_required_list(self):
        self.assertIn('if [ "$MODEL" != "hg5382a" ]', self.prepare)
        self.assertIn("REQUIRED_MODEL_PKGS", self.prepare)

    def test_an7581_uses_arm64_neon_bs_software_aes(self):
        for token in (
            "CONFIG_CRYPTO_AES_ARM64=y",
            "CONFIG_CRYPTO_AES_ARM64_NEON_BLK=y",
            "CONFIG_CRYPTO_AES_ARM64_BS=y",
            "CONFIG_CRYPTO_XTS=y",
        ):
            # prepare.sh sets these via set_kconfig; build.sh asserts them.
            self.assertIn(token.split("=")[0], self.prepare)
            self.assertIn(token.split("=")[0], self.build)

    def test_an7581_rejects_ce_but_not_neon(self):
        self.assertIn("CONFIG_CRYPTO_AES_ARM64_CE", self.build)
        self.assertIn("不应启用 ARMv8 Crypto Extensions CE", self.build)
        # NEON/BS must not be treated as forbidden CE
        forbidden = (
            "CONFIG_CRYPTO_(AES_ARM64|GHASH_ARM64_CE)(_[A-Z0-9_]+)?=y"
        )
        self.assertNotIn(forbidden, self.build)

    def test_mf_requires_hardware_aes_and_neon_fallback(self):
        for token in (
            "CONFIG_CRYPTO_AES_ARM64_CE_BLK",
            "CONFIG_CRYPTO_AES_ARM64_NEON_BLK",
            "CONFIG_CRYPTO_AES_ARM64_BS",
            "CONFIG_CRYPTO_GHASH_ARM64_CE",
            "CONFIG_CRYPTO_XTS",
        ):
            self.assertIn(token, self.build)

    def test_revision_is_r11(self):
        self.assertEqual((REPO / "config/REVISION").read_text().strip(), "11")


if __name__ == "__main__":
    unittest.main(verbosity=2)
