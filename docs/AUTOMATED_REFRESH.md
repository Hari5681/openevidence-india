# Hosted data refresh

For local development, run `python -m app.cli refresh-worldbank` with the project's virtual environment. The instructions below apply to an existing HTTPS deployment.

1. In GitHub repository settings, add the Actions variable `OE_DEPLOYMENT_URL` with your deployed app's HTTPS base URL.
2. Add the Actions secret `OE_INGEST_ADMIN_TOKEN`. Its value must match the deployment's `INGEST_ADMIN_TOKEN`.
3. In Actions, select **Weekly World Bank India refresh** and choose **Run workflow**. Check the three results in the run log and reload the dashboard.

The workflow runs every Monday at 11:07 AM IST while its deployment variable is configured. It calls the authenticated batch endpoint and retries temporary network failures. The server validates and saves all three series together. If validation fails, the previously saved observations remain available.

To rotate the token, replace it in the deployment environment and the GitHub secret. Store values in the host and GitHub settings.
