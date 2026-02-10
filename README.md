# Estimate Error tracking

This interactive python notebook queries the issues in the Bloom infrastructure GitHub project
tracker and calculates the error in estimates.

To run:

1. Generate a GitHub token with the correct access permissions (see below).
2. Copy the `.env.example` file to `.env`.
3. Update the value of the `GITHUB_TOKEN` in the `.env` file to have your token.
2. Install uv: https://docs.astral.sh/uv/getting-started/installation/.
3. Run `uv run marimo edit --sandbox notebook.py`.

The notebook should automatically open in a new web browser tab (or manually open the URL printed to
the terminal).

## GITHUB_TOKEN

Follow the steps in
https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens#creating-a-fine-grained-personal-access-token.

In the 'New fine-grained personal access token' creation screen:

1. In the 'Resource owner' dropdown, select 'bloom-housing'.
2. In the 'Repository access' selection, select 'Public repositories'.
3. In the 'Permissions' section, click the 'Add permissions' button. Select the 'Projects'
   option. Ensure the 'Access' configuration is set to 'Read-only'.
4. Click the 'Generate token' button. **Make sure to copy the token value, once you navigate away
   you will not be able to see it again and will have to generate a new token.**
