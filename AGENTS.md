# Home Assistant release requirements

Apply this checklist to every update distributed to users, including hotfixes. Record the results in the release issue, pull request or GitHub Release notes.

1. Choose one release number (X.Y.Z). Synchronize the integration manifest, dashboard version shown to users, distribution metadata, and bundled assets wherever the project declares a version. Check the built package as well as the source. Keep storage schema versions independent of release numbers.
2. Before publishing, upgrade a populated test installation in place from the previous distributed version. When moving from commit-based Marketplace installs to numbered releases, also test that upgrade path. Record the starting version, representative settings and history, then compare after the update and restart. Preserve configuration entries, entity identities, user selections, and recorded history. For battery history, verify older readings and maintenance records remain accessible and new records continue under the same device. Apply each check to the features the project provides. Resolve data loss before publication.
3. Tag the tested commit with its release number (normally vX.Y.Z) and publish a GitHub Release for that tag. Verify the published tag resolves to the tested commit and any attached installable files match the tested build. Mark test releases as prereleases. Issue corrections under a new version.
4. For Marketplace projects, refresh repository information in a test Home Assistant instance. Check that the available update displays the actual release number, install through Marketplace, and verify the installed number against the integration and dashboard wherever present. Record the displayed values and the upgrade outcome. A commit hash, stale number or missing update keeps Marketplace verification open.
5. Report any pending live checks explicitly. Mark the update verified only after the applicable checks pass. For projects distributed outside Marketplace, record the distribution channel and verify its installed version.

## Marketplace update notes

For every Marketplace release, including hotfixes, put a short, user-facing summary in the GitHub Release body and the same text near the top of the README in the tagged commit. Include the release number and concrete changes. Lead with any required user action or breaking change. Before installing on the upgrade test instance, open **Settings → Updates**, select the pending project update, and verify that its dialog displays the expected version and summary. Record the result with the other release checks. If the dialog cannot be inspected, record that verification as pending.

## Permanent architecture standard

Discover dynamically. Identify persistently. Configure individually. Never hardcode the user's installation.

HomeStar should independently know when a timer is expected to finish, reconcile that information with Alexa, and never confuse a stale sensor, a submitted command or a delayed notification with a confirmed physical device action.

No physical command testing without owner coordination. Regular numbered owner releases only after intentional validation; no catalog submission or promotion without approval. Keep dashboard and Companion versioning independent.
