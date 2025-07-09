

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