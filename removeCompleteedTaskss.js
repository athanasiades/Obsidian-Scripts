// =============================================================================
// removeCompleteedTaskss.js
// QuickAdd Macro Script
// -----------------------------------------------------------------------------
// PURPOSE:
//   Removes all completed and cancelled task lines from the currently active
//   Obsidian note.
//
// BEHAVIOR:
//   - Reads the active file's content
//   - Filters out any lines beginning with "- [x]" (completed tasks)
//   - Filters out any lines beginning with "- [-]" (cancelled tasks)
//   - Writes the cleaned content back to the file
//
// USAGE:
//   Trigger via a QuickAdd Macro assigned to this script.
//   The active file in the editor will be modified in place.
//
// INPUTS:  None (operates on the active file)
// OUTPUTS: Modified active file with completed/cancelled task lines removed
// =============================================================================

module.exports = async (params) => {
    // Access Obsidian's app object and get the current active file
    const { app } = params;
    const file = app.workspace.getActiveFile();

    if (!file) {
        new Notice("No active file found. Open a file and try again.");
        return;
    }

    try {
        // Read the content of the active file
        const content = await app.vault.read(file);

        // Split the content into lines and remove lines starting with "- [ ]"
        const lines = content.split("\n");
        const updLinesNoX = lines.filter(line => !line.trim().startsWith("- [x]"));
        const updatedLines = updLinesNoX.filter(line => !line.trim().startsWith("- [-]"));
        // Join the remaining lines back together
        const updatedContent = updatedLines.join("\n");

        // Save the updated content back to the file
        await app.vault.modify(file, updatedContent);

        new Notice("Incomplete tasks removed successfully.");
    } catch (error) {
        console.error("Error removing incomplete tasks:", error);
        new Notice("An error occurred. Check the console for details.");
    }
};
