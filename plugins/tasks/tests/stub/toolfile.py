"""Stands in for the toolfile SDK in tests: the merged config comes from TASK_TEST_TOOLFILE."""

import json
import os


def load(directory=None):
    return json.loads(os.environ.get('TASK_TEST_TOOLFILE', '{}'))
