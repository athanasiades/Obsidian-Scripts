module.exports = async (params) => {
    const { app, quickAddApi } = params;

    // Get the active file
    const activeFile = app.workspace.getActiveFile();

    if (!activeFile) {
        new Notice("No active file selected");
        return;
    }

    // Prompt user for date offset (default: 0 for today)
    const offsetInput = await quickAddApi.inputPrompt(
        "Date offset from today",
        "0",  // Default value
        "Enter a number (e.g., 1 for tomorrow, -1 for yesterday)"
    );

    // User cancelled the prompt
    if (offsetInput === undefined || offsetInput === null) {
        return;
    }

    // Parse the offset as integer, default to 0 if empty
    const offset = offsetInput.trim() === "" ? 0 : parseInt(offsetInput, 10);

    if (isNaN(offset)) {
        new Notice("Invalid number entered");
        return;
    }

    // Get the file content
    const content = await app.vault.read(activeFile);

    // Remove timekeep block contents (keeps the empty block structure)
    const cleanedContent = content.replace(
        /```timekeep\n[\s\S]*?\n```/g,
        "```timekeep\n```"
    );

    // Generate new filename using moment.js format with offset
    const targetDate = moment().add(offset, 'days');
    const newFileName = targetDate.format("YYYY-MM-DD - dddd - ww");

    // Get the folder path of the current file
    const folderPath = activeFile.parent ? activeFile.parent.path : "";

    // Construct full path for new file
    const newFilePath = folderPath
        ? `${folderPath}/${newFileName}.md`
        : `${newFileName}.md`;

    // Check if file already exists
    const existingFile = app.vault.getAbstractFileByPath(newFilePath);
    if (existingFile) {
        new Notice(`File already exists: ${newFileName}.md`);
        return;
    }

    // Create the new file
    try {
        const newFile = await app.vault.create(newFilePath, cleanedContent);
        new Notice(`Created: ${newFileName}.md (offset: ${offset} days)`);

        // Optionally open the new file
        await app.workspace.getLeaf().openFile(newFile);
    } catch (error) {
        new Notice(`Error creating file: ${error.message}`);
        console.error("QuickAdd copy script error:", error);
    }
};