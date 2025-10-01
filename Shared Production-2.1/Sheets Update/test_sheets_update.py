import unittest
from unittest.mock import patch, MagicMock, mock_open

import sheets_update
from sheets_update import Sheets, Checkout_Sheet


class TestSheets(unittest.TestCase):
    def setUp(self):
        # Avoid file system access on init
        self._load_patcher = patch.object(Sheets, "_load_sheet_id", autospec=True)
        self.mock_load = self._load_patcher.start()
        self.addCleanup(self._load_patcher.stop)

    @patch.object(Sheets, "_save_sheet_id")
    @patch("requests.post")
    def test_duplicate_sheet_saves_id(self, mock_post: MagicMock, mock_save: MagicMock):
        mock_post.return_value.ok = True
        mock_post.return_value.json.return_value = {"sheetId": "abc123"}

        s = Sheets(job_number="SO12345")
        s.duplicate_sheet()

        self.assertEqual(s.sheet_id, "abc123")
        mock_save.assert_called_once()

    @patch("requests.post")
    def test_populate_sheet_includes_stage_type(self, mock_post: MagicMock):
        data = {"A1": "v"}
        s = Sheets(job_number="SO1", stage_type="HX-100", data=data)
        s.populate_sheet()

        self.assertTrue(mock_post.called)
        args, kwargs = mock_post.call_args
        self.assertIn("json", kwargs)
        payload = kwargs["json"]
        self.assertEqual(payload.get("token"), s.token)
        self.assertEqual(payload.get("jobName"), "SO1")
        self.assertEqual(payload.get("action"), "populate")
        self.assertIn("stageType", payload)

    @patch("requests.post")
    def test_populate_sheet_without_stage_type(self, mock_post: MagicMock):
        data = {"A1": "v"}
        s = Sheets(job_number="SO2", data=data)
        s.populate_sheet()

        args, kwargs = mock_post.call_args
        payload = kwargs["json"]
        self.assertNotIn("stageType", payload)

    @patch("requests.post")
    def test_kp_sheet_payload(self, mock_post: MagicMock):
        kp = [[1], [2], [3], [4], [5], [6]]
        s = Sheets(job_number="SO3", stage_type="HX-200", kp_data=kp)
        s.kp_sheet()

        args, kwargs = mock_post.call_args
        payload = kwargs["json"]
        self.assertEqual(payload.get("jobName"), "SO3")
        self.assertEqual(payload.get("stageType"), "HX-200")
        # Verify kpData shape was flattened to single row
        import json as _json
        self.assertEqual(_json.loads(payload.get("kpData")), [[1, 2, 3, 4, 5, 6]])

    # HTML download tests removed because download_google_sheet_as_html is not present in current code

    def test_load_sheet_id_reads_json_on_init(self):
        # Stop setUp's load patcher for this test to exercise actual logic
        self._load_patcher.stop()

        fake_dir = "C:/fake"
        json_content = '{"sheet_id": "xyz"}'

        with patch("os.getcwd", return_value=fake_dir), \
             patch("os.path.abspath", return_value=fake_dir + "/sheets_update.py"), \
             patch("os.path.dirname", return_value=fake_dir), \
             patch("os.chdir") as _mock_chdir, \
             patch("os.path.exists", return_value=True), \
             patch("builtins.open", mock_open(read_data=json_content)):

            s = Sheets(job_number="SO6")
            self.assertEqual(s.sheet_id, "xyz")


class TestCheckoutSheet(unittest.TestCase):
    def setUp(self):
        self._load_patcher = patch.object(Sheets, "_load_sheet_id", autospec=True)
        self._load_patcher.start()
        self.addCleanup(self._load_patcher.stop)

    @patch.object(Sheets, "_save_sheet_id")
    @patch("requests.post")
    def test_checkout_duplicate_sheet_uses_endpoint_and_saves(self, mock_post: MagicMock, mock_save: MagicMock):
        mock_post.return_value.ok = True
        mock_post.return_value.json.return_value = {"sheetId": "CHK1"}

        c = Checkout_Sheet(job_number="SO7")
        result = c.duplicate_sheet()

        self.assertEqual(c.sheet_id, "CHK1")
        self.assertIsNotNone(result)
        mock_save.assert_called_once()

    @patch("requests.post")
    def test_checkout_populate_uses_flat_json(self, mock_post: MagicMock):
        data = {"axis_x": 1.0, "status": "Pass"}
        c = Checkout_Sheet(job_number="SO8", data=data)
        c.populate_sheet()

        args, kwargs = mock_post.call_args
        payload = kwargs["json"]
        self.assertEqual(payload.get("action"), "populate")
        import json as _json
        self.assertEqual(_json.loads(payload.get("cellData")), data)


if __name__ == "__main__":
    unittest.main(verbosity=2)


