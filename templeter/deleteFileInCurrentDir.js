/**
 * Templater User Script: deleteFileInCurrentDir.js
 * 
 * Deletes a file with the given name in the same directory as the current note.
 * 
 * Usage in template:
 *   <% tp.user.deleteFileInCurrentDir("filename.md") %>
 *   <% tp.user.deleteFileInCurrentDir("Untitled") %>  // .md extension optional
 */

async function deleteFileInCurrentDir(tp, filename) {
    const app = tp.app;
    const currentFile = tp.config.target_file;
    
    // Get the current file's parent folder path
    const folderPath = currentFile.parent?.path ?? "";
    
    // Ensure filename has .md extension
    const targetFilename = filename.endsWith(".md") ? filename : `${filename}.md`;
    
    // Build full path to target file
    const targetPath = folderPath ? `${folderPath}/${targetFilename}` : targetFilename;
    
    // Get the file object
    const targetFile = app.vault.getAbstractFileByPath(targetPath);
    
    if (targetFile) {
        try {
            await app.vault.delete(targetFile);
            console.log(`Deleted: ${targetPath}`);
            return `Deleted: ${targetFilename}`;
        } catch (error) {
            console.error(`Failed to delete ${targetPath}:`, error);
            return `Error deleting: ${targetFilename}`;
        }
    } else {
        console.log(`File not found: ${targetPath}`);
        return `Not found: ${targetFilename}`;
    }
}

module.exports = deleteFileInCurrentDir;