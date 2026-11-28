"""Mock selection policy, no macOS/Xcode execution on this device."""
import tempfile
import unittest
from pathlib import Path
from ci.select_diagnostic_xcode import inventory, required_tier, select


def row(path, sdk, simulator=None):
    return {'developerDirectory': str(Path(path).resolve()), 'xcode': 'Xcode fixture',
            'iphoneosSDK': sdk, 'simulatorSDK': simulator if simulator is not None else sdk}


class DiagnosticXcodeSelectionTests(unittest.TestCase):
    def test_26_only_fails_and_27_1_is_not_invented(self):
        with self.assertRaisesRegex(ValueError, 'No installed Xcode'):
            select([row('/fixture/Xcode26', '26.5')], '27.1')

    def test_selects_highest_real_sdk_not_app_name(self):
        entries = [row('/fixture/Xcode99', '26.5'), row('/fixture/Xcode27', '27.1'), row('/fixture/new', '27.2')]
        self.assertEqual(select(entries, '27.1')['iphoneosSDK'], '27.2')

    def test_explicit_unsupported_override_is_not_silently_ignored(self):
        entries = [row('/fixture/old', '26.5'), row('/fixture/new', '27.2')]
        with self.assertRaises(ValueError):
            select(entries, '27.1', '/fixture/old')
        self.assertEqual(select(entries, '27.1', '/fixture/new')['iphoneosSDK'], '27.2')

    def test_missing_or_older_simulator_is_not_accepted(self):
        with self.assertRaises(ValueError):
            select([row('/fixture/xcode', '27.1', '26.5')], '27.1')
        with self.assertRaises(ValueError):
            select([row('/fixture/xcode', '27.1beta')], '27.1')

    def test_reads_upstream_tier_without_overriding_it(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'Makefile'
            path.write_text('IOS_SDK_TIER := 27.1\n')
            self.assertEqual(required_tier(path), '27.1')
            path.write_text('IOS_SDK_TIER := 27.1\nIOS_SDK_TIER := 26.5\n')
            with self.assertRaises(ValueError):
                required_tier(path)

    def test_inventory_probes_each_installed_xcode_with_its_own_environment(self):
        with tempfile.TemporaryDirectory() as folder:
            app = Path(folder) / 'Xcode_27.1.app/Contents/Developer'
            app.mkdir(parents=True)
            calls = []
            def fake(argv, env):
                calls.append((argv, env['DEVELOPER_DIR']))
                return 'Xcode 27.1' if argv[0] == 'xcodebuild' else '27.1'
            entries = inventory(Path(folder), run=fake)
            self.assertEqual(len(entries), 1)
            self.assertEqual(len(calls), 3)
            self.assertTrue(all(path == str(app.resolve()) for _, path in calls))
            self.assertEqual(select(entries, '27.1')['iphoneosSDK'], '27.1')


if __name__ == '__main__':
    unittest.main()
