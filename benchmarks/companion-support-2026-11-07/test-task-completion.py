"""Standard-library tests for appendable task-duration aggregation. No inference."""
import csv
import importlib.util
import math
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('plot_task_completion', Path(__file__).with_name('plot-task-completion.py'))
chart = importlib.util.module_from_spec(spec)
spec.loader.exec_module(chart)


class TaskTimingTests(unittest.TestCase):
    def setUp(self):
        with chart.CSV.open(newline='') as stream:
            self.rows = list(csv.DictReader(stream))

    def aggregate(self, rows, verify_sources=True):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'tasks.csv'
            with path.open('w') as stream:
                writer = csv.DictWriter(stream, fieldnames=list(self.rows[0]), lineterminator='\n')
                writer.writeheader()
                writer.writerows(rows)
            return chart.summarize(path, verify_sources)

    def test_retained_run_values(self):
        rows = chart.summarize()
        self.assertEqual([(r['quantization'], r['tasks'], r['passed']) for r in rows],
                         [('BF16', 10, 10), ('Q8_0', 10, 8)])
        for row, mean, p95 in zip(rows, [167.07215307749865, 145.1250037004007],
                                  [232.5316314291005, 255.88057661490734]):
            self.assertTrue(math.isclose(row['mean_seconds'], mean))
            self.assertTrue(math.isclose(row['p95_seconds'], p95))

    def test_duplicate_rejected(self):
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            self.aggregate(self.rows + [self.rows[0]])

    def test_incomplete_cohort_rejected(self):
        with self.assertRaisesRegex(ValueError, 'Incomplete'):
            self.aggregate(self.rows[1:])

    def test_source_disagreement_rejected(self):
        self.rows[0]['duration_seconds'] = '999'
        with self.assertRaisesRegex(ValueError, 'CSV/source'):
            self.aggregate(self.rows)

    def test_nonfinite_or_negative_duration_rejected(self):
        for value in ['nan', 'inf', '-1', '0']:
            with self.subTest(value=value):
                self.rows[0]['duration_seconds'] = value
                with self.assertRaisesRegex(ValueError, 'Invalid duration'):
                    self.aggregate(self.rows)

    def test_inconsistent_metadata_rejected(self):
        self.rows[1]['kv_cache'] = 'Q8_0'
        with self.assertRaisesRegex(ValueError, 'Inconsistent'):
            self.aggregate(self.rows)

    def test_append_complete_run_without_code_changes(self):
        # Synthetic rows are temporary test data, never published benchmark results.
        extra = [{**r, 'run_id': 'test-only-future-run', 'run_date': '2099-01-01'}
                 for r in self.rows[:10]]
        result = self.aggregate(self.rows + extra, verify_sources=False)
        self.assertEqual(len(result), 3)
        self.assertEqual(result[-1]['run_id'], 'test-only-future-run')
        self.assertEqual(result[-1]['tasks'], 10)

    def test_interpolated_percentile(self):
        self.assertAlmostEqual(chart.percentile([1, 10], .95), 9.55)


if __name__ == '__main__':
    unittest.main()
