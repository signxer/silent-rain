import asyncio
import ssl
import unittest
import urllib.error
from unittest.mock import Mock, patch

from main import DeepSeekCertificateError, DeepSeekClient, _deepseek_ssl_context


class DeepSeekTLSTests(unittest.TestCase):
    @patch("main.sys.platform", "win32")
    @patch.dict("os.environ", {"SSL_CERT_FILE": "", "SSL_CERT_DIR": ""})
    @patch("main.ssl.create_default_context")
    def test_windows_keeps_system_roots_and_adds_public_bundle(self, create):
        bundle = Mock()
        bundle.where.return_value = "cacert.pem"
        with patch.dict("sys.modules", {"certifi": bundle}):
            self.assertIs(_deepseek_ssl_context(), create.return_value)
        create.return_value.load_verify_locations.assert_called_once_with(cafile="cacert.pem")

    @patch("main.sys.platform", "darwin")
    @patch.dict("os.environ", {"SSL_CERT_FILE": "", "SSL_CERT_DIR": ""})
    @patch("main.os.path.isfile", return_value=True)
    @patch("main.ssl.create_default_context")
    def test_empty_bundled_store_uses_macos_roots(self, create, _exists):
        context = create.return_value
        context.get_ca_certs.return_value = []
        self.assertIs(_deepseek_ssl_context(), context)
        context.load_verify_locations.assert_called_once_with(cafile="/etc/ssl/cert.pem")

    @patch("main.sys.platform", "darwin")
    @patch.dict("os.environ", {"SSL_CERT_FILE": "custom.pem"})
    @patch("main.ssl.create_default_context")
    def test_explicit_ca_is_preserved(self, create):
        create.return_value.get_ca_certs.return_value = []
        _deepseek_ssl_context()
        create.return_value.load_verify_locations.assert_not_called()

    def test_verification_is_required_and_cert_failure_is_not_retried(self):
        client = DeepSeekClient("fixture")
        exc = urllib.error.URLError(ssl.SSLCertVerificationError("self signed certificate"))
        with patch("urllib.request.urlopen", side_effect=exc) as send:
            with self.assertRaisesRegex(DeepSeekCertificateError, "证书"):
                asyncio.run(client.chat([], retries=3))
            send.assert_called_once()
            context = send.call_args.kwargs["context"]
            self.assertTrue(context.check_hostname)
            self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
