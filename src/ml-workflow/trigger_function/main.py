"""Cloud Run function (2nd gen): new data in the bucket -> retraining pipeline. Deployed by deploy.sh.

The logic and its tests live in ml_workflow/trigger.py; deploy.sh copies that package next to this file.
"""

import functions_framework

from ml_workflow.trigger import handle_pubsub_event


@functions_framework.cloud_event
def on_new_data(event):
    handle_pubsub_event(event)
