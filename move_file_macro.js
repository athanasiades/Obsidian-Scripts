// =============================================================================
// move_file_macro.js
// QuickAdd Macro Script
// -----------------------------------------------------------------------------
// PURPOSE:
//   Moves one or more user-selected vault files to a predefined target folder.
//
// BEHAVIOR:
//   - Prompts the user to select files (via QuickAdd's getSelectedFiles API)
//   - Iterates the selected files and renames/moves each to the target folder
//     using app.vault.rename()
//   - Displays a Notice confirming how many files were moved
//
// USAGE:
//   Trigger via a QuickAdd Macro. Update the targetFolder constant to the
//   desired destination path before use.
//
// NOTE: This script uses an async IIFE pattern without module.exports —
//       it may need to be wrapped in module.exports for standard QuickAdd
//       macro registration. Also, quickAdd.api.getSelectedFiles() availability
//       depends on QuickAdd version.
//
// INPUTS:
//   - User selection via file picker prompt
//   - targetFolder constant (hardcoded — change before deploying)
//
// OUTPUTS:
//   - Selected files moved to targetFolder in the vault
//   - Notice confirming the move count
// =============================================================================

async function() {
    const targetFolder = "/TargetFolder"; // Change to your desired folder

    // Prompt user to select files
    const selectedFiles = await quickAdd.api.getSelectedFiles();

    if (!selectedFiles || selectedFiles.length === 0) {
        new Notice("No files selected.");
        return;
    }

    for (const file of selectedFiles) {
        const fileName = file.basename + "." + file.extension;
        const newPath = targetFolder + "/" + fileName;
        await this.app.vault.rename(file, newPath);
    }

    new Notice(`Moved ${selectedFiles.length} file(s) to ${targetFolder}`);
}
