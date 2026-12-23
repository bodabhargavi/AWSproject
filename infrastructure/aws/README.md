# AWS adapter boundary

The Boto3 adapters used by the application are in `backend/aws/adapters.py`; their wiring is in `backend/runtime.py`. Configure only existing resources using environment variables. Resource creation and deployment are documented in the root [AWS_SETUP.md](../../AWS_SETUP.md). This directory does not contain credentials or provisioning code.
