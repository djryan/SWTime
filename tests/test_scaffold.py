"""Scaffold verification tests for the resource-only WFF v2 Gradle project."""

import os
from pathlib import Path
import stat
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET

REPO_ROOT = Path(__file__).resolve().parent.parent
ANDROID_NS = "{http://schemas.android.com/apk/res/android}"


class GradleScaffoldTests(unittest.TestCase):
    """Verify root and app Gradle configuration for resource-only WFF v2."""

    def test_settings_gradle_includes_app_module_and_repositories(self) -> None:
        settings_path = REPO_ROOT / "settings.gradle.kts"
        self.assertTrue(settings_path.is_file(), "settings.gradle.kts must exist")
        content = settings_path.read_text(encoding="utf-8")

        self.assertIn("pluginManagement", content)
        self.assertIn("dependencyResolutionManagement", content)
        self.assertIn("google()", content)
        self.assertIn("mavenCentral()", content)
        self.assertRegex(content, r'include\(\s*":app"\s*\)')

    def test_root_build_gradle_declares_agp_without_kotlin_plugin(self) -> None:
        build_path = REPO_ROOT / "build.gradle.kts"
        self.assertTrue(build_path.is_file(), "Root build.gradle.kts must exist")
        content = build_path.read_text(encoding="utf-8")

        self.assertRegex(
            content,
            r'id\(\s*"com\.android\.application"\s*\)\s+version\s+"(?:8\.\d+|9\.\d+)\.\d+"\s+apply\s+false',
        )
        self.assertNotIn("org.jetbrains.kotlin", content)

    def test_gradle_properties_configures_resource_only_android_build(self) -> None:
        props_path = REPO_ROOT / "gradle.properties"
        self.assertTrue(props_path.is_file(), "gradle.properties must exist")
        content = props_path.read_text(encoding="utf-8")

        self.assertIn("org.gradle.jvmargs=", content)
        self.assertIn("android.nonTransitiveRClass=true", content)

    def test_app_build_gradle_targets_wear_os_5_resource_only_wff(self) -> None:
        app_build_path = REPO_ROOT / "app" / "build.gradle.kts"
        self.assertTrue(app_build_path.is_file(), "app/build.gradle.kts must exist")
        content = app_build_path.read_text(encoding="utf-8")

        self.assertRegex(content, r'id\(\s*"com\.android\.application"\s*\)')
        self.assertNotIn("org.jetbrains.kotlin", content)
        self.assertNotIn("kotlin(", content)

        self.assertRegex(content, r'namespace\s*=\s*"com\.swtime\.deathstar"')
        self.assertRegex(content, r'applicationId\s*=\s*"com\.swtime\.deathstar"')
        self.assertRegex(content, r"\bcompileSdk\s*=\s*(?:34|35|36|37)\b")
        self.assertRegex(content, r"\bminSdk\s*=\s*34\b")
        self.assertRegex(content, r"\btargetSdk\s*=\s*(?:34|35|36|37)\b")

        # Zero Kotlin/Java source dependencies
        self.assertNotRegex(
            content,
            r"\b(implementation|api|compileOnly|runtimeOnly|kapt|ksp)\s*\(",
            "Resource-only WFF module must declare zero code dependencies",
        )


class AndroidManifestTests(unittest.TestCase):
    """Verify AndroidManifest.xml meets Wear OS 5+ WFF v2 constraints."""

    def test_manifest_declares_watch_feature_wff_v2_has_code_false_and_no_service(
        self,
    ) -> None:
        manifest_path = REPO_ROOT / "app" / "src" / "main" / "AndroidManifest.xml"
        self.assertTrue(manifest_path.is_file(), "AndroidManifest.xml must exist")

        root = ET.parse(manifest_path).getroot()
        self.assertEqual(root.tag, "manifest")

        watch_features = [
            el.attrib.get(f"{ANDROID_NS}name")
            for el in root.findall("uses-feature")
        ]
        self.assertIn("android.hardware.type.watch", watch_features)

        application = root.find("application")
        self.assertIsNotNone(application, "<application> element is required")
        assert application is not None

        self.assertEqual(
            application.attrib.get(f"{ANDROID_NS}hasCode"),
            "false",
            "WFF v2 packages must set android:hasCode='false'",
        )
        self.assertEqual(
            application.attrib.get(f"{ANDROID_NS}label"),
            "@string/app_name",
        )

        properties = {
            prop.attrib.get(f"{ANDROID_NS}name"): prop.attrib.get(f"{ANDROID_NS}value")
            for prop in application.findall("property")
        }
        self.assertEqual(
            properties.get("com.google.wear.watchface.format.version"),
            "2",
        )

        self.assertEqual(
            root.findall(".//service"),
            [],
            "WFF v2 watch face must declare zero <service> tags",
        )


class WatchFaceResourceTests(unittest.TestCase):
    """Verify watch_face_info.xml, strings.xml, and starter watchface.xml."""

    def test_watch_face_info_xml_declares_preview_and_editable_metadata(self) -> None:
        info_path = (
            REPO_ROOT / "app" / "src" / "main" / "res" / "xml" / "watch_face_info.xml"
        )
        self.assertTrue(info_path.is_file(), "watch_face_info.xml must exist")

        root = ET.parse(info_path).getroot()
        self.assertEqual(root.tag, "WatchFaceInfo")

        children = {child.tag: child.attrib.get("value") for child in root}
        self.assertEqual(children.get("Preview"), "@drawable/preview")
        self.assertEqual(children.get("Editable"), "true")
        self.assertEqual(children.get("Category"), "CATEGORY_EMPTY")
        self.assertEqual(children.get("AvailableInRetail"), "true")

    def test_strings_xml_defines_app_name_and_telemetry_slot_labels(self) -> None:
        strings_path = (
            REPO_ROOT / "app" / "src" / "main" / "res" / "values" / "strings.xml"
        )
        self.assertTrue(strings_path.is_file(), "strings.xml must exist")

        root = ET.parse(strings_path).getroot()
        self.assertEqual(root.tag, "resources")

        strings = {
            el.attrib["name"]: (el.text or "").strip()
            for el in root.findall("string")
            if "name" in el.attrib
        }
        self.assertTrue(strings.get("app_name"), "app_name string must be non-empty")
        for key in (
            "slot_top_bezel_name",
            "slot_upper_left_flank_name",
            "slot_upper_right_flank_name",
        ):
            self.assertTrue(
                strings.get(key),
                f"{key} string resource must be defined for Telemetry Slot picker",
            )

    def test_watchface_xml_uses_408_canvas_and_true_oled_black_scene(self) -> None:
        wf_path = REPO_ROOT / "app" / "src" / "main" / "res" / "raw" / "watchface.xml"
        self.assertTrue(wf_path.is_file(), "watchface.xml must exist")

        root = ET.parse(wf_path).getroot()
        self.assertEqual(root.tag, "WatchFace")
        self.assertEqual(root.attrib.get("width"), "408")
        self.assertEqual(root.attrib.get("height"), "408")

        scene = root.find("Scene")
        self.assertIsNotNone(scene, "<Scene> element is required inside <WatchFace>")
        assert scene is not None
        self.assertEqual(
            (scene.attrib.get("backgroundColor") or "").upper(),
            "#FF000000",
        )


def _write_executable(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8", newline="\n")
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


class HelperScriptsTests(unittest.TestCase):
    """Verify scripts/validate.sh and scripts/sideload.sh structure and behavior."""

    def test_scripts_exist_are_executable_use_lf_and_pass_bash_syntax_check(
        self,
    ) -> None:
        common_path = REPO_ROOT / "scripts" / "_common.sh"
        self.assertTrue(common_path.is_file(), "scripts/_common.sh must exist")
        common_raw = common_path.read_bytes()
        self.assertNotIn(b"\r", common_raw, "scripts/_common.sh must use LF line endings")
        common_check = subprocess.run(
            ["bash", "-n", str(common_path)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(
            common_check.returncode,
            0,
            f"bash -n failed for scripts/_common.sh: {common_check.stderr}",
        )

        for script_name in ("validate.sh", "sideload.sh"):
            script_path = REPO_ROOT / "scripts" / script_name
            self.assertTrue(script_path.is_file(), f"scripts/{script_name} must exist")
            self.assertTrue(
                os.access(script_path, os.X_OK),
                f"scripts/{script_name} must be executable",
            )
            raw = script_path.read_bytes()
            self.assertNotIn(
                b"\r", raw, f"scripts/{script_name} must use LF line endings"
            )
            self.assertTrue(
                raw.startswith(b"#!/usr/bin/env bash\n"),
                f"scripts/{script_name} must start with #!/usr/bin/env bash",
            )
            result = subprocess.run(
                ["bash", "-n", str(script_path)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(
                result.returncode,
                0,
                f"bash -n failed for scripts/{script_name}: {result.stderr}",
            )

    def test_validate_script_fails_with_actionable_error_when_validator_jar_missing(
        self,
    ) -> None:
        script_path = REPO_ROOT / "scripts" / "validate.sh"
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            fake_java = tmp_dir / "java"
            _write_executable(fake_java, "#!/usr/bin/env bash\nexit 0\n")
            fake_gradle = tmp_dir / "gradle"
            _write_executable(fake_gradle, "#!/usr/bin/env bash\nexit 0\n")

            env = {
                "PATH": f"{tmp_dir}:/usr/bin:/bin",
                "JAVA_BIN": str(fake_java),
                "GRADLE_CMD": str(fake_gradle),
                "WFF_VALIDATOR_JAR": str(tmp_dir / "missing-validator.jar"),
                "MEMORY_FOOTPRINT_JAR": str(tmp_dir / "missing-footprint.jar"),
            }
            result = subprocess.run(
                [str(script_path)],
                capture_output=True,
                text=True,
                env=env,
                check=False,
            )
            self.assertNotEqual(result.returncode, 0)
            combined_output = result.stdout + result.stderr
            self.assertIn("WFF_VALIDATOR_JAR", combined_output)

    def test_validate_script_executes_validator_build_and_memory_footprint_with_caps(
        self,
    ) -> None:
        script_path = REPO_ROOT / "scripts" / "validate.sh"
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            log_file = tmp_dir / "calls.log"
            validator_jar = tmp_dir / "wff-validator.jar"
            footprint_jar = tmp_dir / "memory-footprint.jar"
            apk_path = tmp_dir / "app-debug.apk"
            validator_jar.write_bytes(b"stub")
            footprint_jar.write_bytes(b"stub")

            fake_java = tmp_dir / "java"
            _write_executable(
                fake_java,
                f"#!/usr/bin/env bash\necho \"JAVA $*\" >> \"{log_file}\"\n",
            )
            fake_gradle = tmp_dir / "gradle"
            _write_executable(
                fake_gradle,
                (
                    "#!/usr/bin/env bash\n"
                    f"echo \"GRADLE $*\" >> \"{log_file}\"\n"
                    f"touch \"{apk_path}\"\n"
                ),
            )

            env = {
                "PATH": f"{tmp_dir}:/usr/bin:/bin",
                "JAVA_BIN": str(fake_java),
                "GRADLE_CMD": str(fake_gradle),
                "WFF_VALIDATOR_JAR": str(validator_jar),
                "MEMORY_FOOTPRINT_JAR": str(footprint_jar),
                "APK_PATH": str(apk_path),
            }
            result = subprocess.run(
                [str(script_path)],
                capture_output=True,
                text=True,
                env=env,
                check=False,
            )
            self.assertEqual(
                result.returncode,
                0,
                f"validate.sh failed: stdout={result.stdout!r} stderr={result.stderr!r}",
            )

            calls = log_file.read_text(encoding="utf-8").splitlines()
            expected_wf = REPO_ROOT / "app" / "src" / "main" / "res" / "raw" / "watchface.xml"
            self.assertEqual(
                calls,
                [
                    f"JAVA -jar {validator_jar} 2 {expected_wf}",
                    "GRADLE assembleDebug",
                    (
                        f"JAVA -jar {footprint_jar} "
                        f"--watch-face {apk_path} "
                        "--ambient-limit-mb 10 "
                        "--active-limit-mb 100"
                    ),
                ],
            )

    def test_sideload_script_fails_with_actionable_error_when_adb_missing(self) -> None:
        script_path = REPO_ROOT / "scripts" / "sideload.sh"
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            fake_gradle = tmp_dir / "gradle"
            _write_executable(fake_gradle, "#!/usr/bin/env bash\nexit 0\n")

            env = {
                "PATH": f"{tmp_dir}:/usr/bin:/bin",
                "GRADLE_CMD": str(fake_gradle),
                "ADB_BIN": str(tmp_dir / "nonexistent-adb"),
            }
            result = subprocess.run(
                [str(script_path)],
                capture_output=True,
                text=True,
                env=env,
                check=False,
            )
            self.assertNotEqual(result.returncode, 0)
            combined_output = result.stdout + result.stderr
            self.assertIn("adb", combined_output.lower())

    def test_sideload_script_builds_installs_and_broadcasts_set_watchface(
        self,
    ) -> None:
        script_path = REPO_ROOT / "scripts" / "sideload.sh"
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            log_file = tmp_dir / "calls.log"
            apk_path = tmp_dir / "app-debug.apk"

            fake_gradle = tmp_dir / "gradle"
            _write_executable(
                fake_gradle,
                (
                    "#!/usr/bin/env bash\n"
                    f"echo \"GRADLE $*\" >> \"{log_file}\"\n"
                    f"touch \"{apk_path}\"\n"
                ),
            )
            fake_adb = tmp_dir / "adb"
            _write_executable(
                fake_adb,
                f"#!/usr/bin/env bash\necho \"ADB $*\" >> \"{log_file}\"\n",
            )

            env = {
                "PATH": f"{tmp_dir}:/usr/bin:/bin",
                "GRADLE_CMD": str(fake_gradle),
                "ADB_BIN": str(fake_adb),
                "APK_PATH": str(apk_path),
            }
            result = subprocess.run(
                [str(script_path)],
                capture_output=True,
                text=True,
                env=env,
                check=False,
            )
            self.assertEqual(
                result.returncode,
                0,
                f"sideload.sh failed: stdout={result.stdout!r} stderr={result.stderr!r}",
            )

            calls = log_file.read_text(encoding="utf-8").splitlines()
            self.assertEqual(
                calls,
                [
                    "GRADLE assembleDebug",
                    f"ADB install -r {apk_path}",
                    (
                        "ADB shell am broadcast "
                        "-a com.google.wearable.app.DEBUG_SURFACE "
                        "--es operation set-watchface "
                        "--es watchFaceId com.swtime.deathstar"
                    ),
                ],
            )

    def test_scripts_resolve_relative_gradle_cmd_from_external_working_directory(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            log_file = tmp_dir / "calls.log"
            validator_jar = tmp_dir / "wff-validator.jar"
            footprint_jar = tmp_dir / "memory-footprint.jar"
            apk_path = tmp_dir / "app-debug.apk"
            validator_jar.write_bytes(b"stub")
            footprint_jar.write_bytes(b"stub")

            fake_java = tmp_dir / "my-java"
            _write_executable(
                fake_java,
                f"#!/usr/bin/env bash\necho \"JAVA $*\" >> \"{log_file}\"\n",
            )
            fake_gradle = tmp_dir / "my-gradle"
            _write_executable(
                fake_gradle,
                (
                    "#!/usr/bin/env bash\n"
                    f"echo \"GRADLE $(pwd) $*\" >> \"{log_file}\"\n"
                    f"touch \"{apk_path}\"\n"
                ),
            )
            fake_adb = tmp_dir / "my-adb"
            _write_executable(
                fake_adb,
                f"#!/usr/bin/env bash\necho \"ADB $*\" >> \"{log_file}\"\n",
            )

            validate_env = {
                "PATH": "/usr/bin:/bin",
                "JAVA_BIN": "./my-java",
                "GRADLE_CMD": "./my-gradle",
                "WFF_VALIDATOR_JAR": "./wff-validator.jar",
                "MEMORY_FOOTPRINT_JAR": "./memory-footprint.jar",
                "APK_PATH": str(apk_path),
            }
            val_res = subprocess.run(
                [str(REPO_ROOT / "scripts" / "validate.sh")],
                cwd=str(tmp_dir),
                capture_output=True,
                text=True,
                env=validate_env,
                check=False,
            )
            self.assertEqual(
                val_res.returncode,
                0,
                f"validate.sh failed with relative GRADLE_CMD: {val_res.stderr}",
            )

            sideload_env = {
                "PATH": "/usr/bin:/bin",
                "GRADLE_CMD": "./my-gradle",
                "ADB_BIN": "./my-adb",
                "APK_PATH": str(apk_path),
            }
            side_res = subprocess.run(
                [str(REPO_ROOT / "scripts" / "sideload.sh")],
                cwd=str(tmp_dir),
                capture_output=True,
                text=True,
                env=sideload_env,
                check=False,
            )
            self.assertEqual(
                side_res.returncode,
                0,
                f"sideload.sh failed with relative GRADLE_CMD: {side_res.stderr}",
            )

            calls = log_file.read_text(encoding="utf-8").splitlines()
            self.assertEqual(
                calls.count(f"GRADLE {REPO_ROOT} assembleDebug"),
                2,
                f"Expected both scripts to run relative GRADLE_CMD inside REPO_ROOT; got {calls}",
            )


if __name__ == "__main__":
    unittest.main()
