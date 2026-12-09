from io import BytesIO
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import reproduce


class SourceReplayTest(unittest.TestCase):
    def test_cli_rejects_checkout_with_no_writes(self):
        target = ROOT / '.source-cache' / 'never-created-test-workspace'
        result = subprocess.run(
            [sys.executable, str(ROOT / 'tools/reproduce.py'), 'capture',
             '--workspace', str(target), '--layer', 'indexes'],
            capture_output=True, text=True, check=False)
        self.assertNotEqual(0, result.returncode)
        self.assertIn('outside the checkout', result.stderr)
        self.assertFalse(target.exists())

    def test_nonempty_layer_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            marker = path / 'clerk.html'
            marker.write_bytes(b'existing')
            with self.assertRaisesRegex(ValueError, 'already exists'):
                reproduce.capture('indexes', path)
            self.assertEqual(b'existing', marker.read_bytes())

    def test_url_checks_do_not_accept_credentials_or_foreign_redirect(self):
        with self.assertRaises(ValueError):
            reproduce.check_url('https://identity@www.toronto.ca/a', reproduce.CITY)
        with self.assertRaises(ValueError):
            reproduce.OfficialRedirect(reproduce.CITY).redirect_request(
                None, None, 302, '', {}, 'https://example.test/')
        with self.assertRaises(ValueError):
            reproduce.check_url('http://www.toronto.ca/a', reproduce.CITY)

    def test_oversized_response_leaves_no_source_or_partial_file(self):
        class Oversized(BytesIO):
            headers = {}
            def geturl(self):
                return 'https://www.toronto.ca/a'

        with tempfile.TemporaryDirectory() as temp:
            dest = Path(temp) / 'source.html'
            opener = Mock()
            opener.open.return_value = Oversized(b'over limit')
            with patch.object(reproduce, 'build_opener', return_value=opener):
                with self.assertRaisesRegex(ValueError, 'byte or time limit'):
                    reproduce.download('https://www.toronto.ca/a', dest, reproduce.CITY, 3)
            self.assertEqual([], list(Path(temp).iterdir()))


if __name__ == '__main__':
    unittest.main()
