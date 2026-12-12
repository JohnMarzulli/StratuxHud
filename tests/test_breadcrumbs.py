import unittest
from unittest.mock import Mock, patch

with patch("requests.Session.get", return_value=Mock(json=lambda: {})):
    from core_services.breadcrumbs import Breadcrumbs
    from data_sources.ahrs_data import AhrsData


class BreadcrumbTrimTests(unittest.TestCase):
    def test_full_trail_drops_the_oldest_report(self):
        crumbs = Breadcrumbs(max_reports=3)
        orientation = AhrsData()
        orientation.roll = 0.0

        for index in range(5):
            orientation.position = [47.0 + index, -122.0]

            # Always due for a new report.
            with patch.object(crumbs, "__get_seconds_since_last_report_time__", return_value=1000.0):
                self.assertTrue(crumbs.update(orientation))

        self.assertEqual(
            [report.position[0] for report in crumbs.__breadcrumbs__],
            [49.0, 50.0, 51.0],
        )


if __name__ == "__main__":
    unittest.main()
