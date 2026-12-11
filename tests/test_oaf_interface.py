import pathlib
import subprocess
import sys
import tempfile
import unittest

REPO = pathlib.Path(__file__).resolve().parents[1]
VALIDATOR = REPO / "scripts/check-oaf-interface.py"
WORKFLOW = REPO / ".github/workflows/build.yml"

VALID_C = """
static struct ubus_method fwx_object_methods[] = {
    UBUS_METHOD("common", ubus_handle_common, def_policy),
};
static struct ubus_object_type fwx_object_type =
    UBUS_OBJECT_TYPE("fwx", fwx_object_methods);
static struct ubus_object fwx_object = {
    .name = "fwx",
    .type = &fwx_object_type,
    .methods = fwx_object_methods,
    .n_methods = ARRAY_SIZE(fwx_object_methods),
};
static void fwx_add_object(struct ubus_object *obj) { ubus_add_object(ubus_ctx, obj); }
int fwx_ubus_init(void) {
    fwx_add_object(&fwx_object);
    return 0;
}
struct json_object *fwx_api_import_feature(struct json_object *req_obj) { return 0; }
"""

VALID_LUA = """
local resp = util.ubus("fwx", "common", {api = "get_feature_info", data = {}})
local resp = util.ubus("fwx", "common", {api = "import_feature", data = {path = path}})
"""


class OafInterfaceTest(unittest.TestCase):
    def validate(self, c_text=VALID_C, lua_text=VALID_LUA):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            c_path = root / "fwx_ubus.c"
            lua_path = root / "oaf_feature.lua"
            c_path.write_text(c_text)
            lua_path.write_text(lua_text)
            return subprocess.run(
                [sys.executable, str(VALIDATOR), str(c_path), str(lua_path)],
                text=True,
                capture_output=True,
            )

    def assert_rejected(self, result, message):
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(message, result.stdout + result.stderr)

    def test_accepts_matching_fwx_daemon_and_luci(self):
        result = self.validate()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_repository_sources_pass(self):
        result = subprocess.run(
            [
                sys.executable,
                str(VALIDATOR),
                str(REPO / "package/OpenAppFilter/open-app-filter/src/fwx_ubus.c"),
                str(REPO / "package/OpenAppFilter/luci-app-oaf/luasrc/controller/oaf_feature.lua"),
            ],
            text=True,
            capture_output=True,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_rejects_legacy_appfilter_daemon_with_new_luci(self):
        self.assert_rejected(self.validate(VALID_C.replace('.name = "fwx"', '.name = "appfilter"')), "fwx")

    def test_rejects_commented_fwx_registration(self):
        c_text = VALID_C.replace("fwx_add_object(&fwx_object);", "/* fwx_add_object(&fwx_object); */")
        self.assert_rejected(self.validate(c_text=c_text), "fwx_add_object")

    def test_rejects_registration_disabled_by_preprocessor(self):
        c_text = VALID_C.replace(
            "    fwx_add_object(&fwx_object);",
            "    #if 0\n    fwx_add_object(&fwx_object);\n    #endif",
        )
        self.assert_rejected(self.validate(c_text=c_text), "fwx_add_object")

    def test_accepts_registration_in_active_else_branch(self):
        c_text = VALID_C.replace(
            "    fwx_add_object(&fwx_object);",
            "    #if 0\n    /* disabled */\n    #else\n    fwx_add_object(&fwx_object);\n    #endif",
        )
        result = self.validate(c_text=c_text)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_rejects_commented_common_method(self):
        c_text = VALID_C.replace(
            'UBUS_METHOD("common", ubus_handle_common, def_policy),',
            '/* UBUS_METHOD("common", ubus_handle_common, def_policy), */',
        )
        self.assert_rejected(self.validate(c_text=c_text), "common")

    def test_accepts_c_and_lua_formatting_variants(self):
        c_text = VALID_C.replace(
            'UBUS_METHOD("common", ubus_handle_common, def_policy),',
            'UBUS_METHOD ( "common" ,\n ubus_handle_common , def_policy ),',
        ).replace('.name = "fwx"', '.name\t=\t"fwx"')
        lua_text = VALID_LUA.replace(
            'util.ubus("fwx", "common", {api = "import_feature", data = {path = path}})',
            "util . ubus ( 'fwx' , 'common' , { api = 'import_feature' , data = { path = path } })",
        )
        result = self.validate(c_text=c_text, lua_text=lua_text)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_accepts_lua_field_order_variant(self):
        lua_text = VALID_LUA.replace(
            '{api = "import_feature", data = {path = path}}',
            '{data = {path = path}, api = "import_feature"}',
        )
        result = self.validate(lua_text=lua_text)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_rejects_luci_legacy_call_with_whitespace(self):
        lua_text = VALID_LUA + "\nlocal old = util . ubus ( 'appfilter' , 'common' , {} )\n"
        self.assert_rejected(self.validate(lua_text=lua_text), "appfilter")


class WorkflowTest(unittest.TestCase):
    def test_tests_trigger_workflow_and_gate_build(self):
        text = WORKFLOW.read_text()
        push_config = text.split("workflow_dispatch:", 1)[0]
        self.assertIn("- 'tests/**'", push_config)
        self.assertIn("\n  test:\n", text)
        self.assertIn("python3 -m unittest discover -s tests -v", text)
        build_job = text.split("\n  build:\n", 1)[1].split("\n  cache-cleanup:", 1)[0]
        self.assertIn("    needs: test\n", build_job)


if __name__ == "__main__":
    unittest.main(verbosity=2)
