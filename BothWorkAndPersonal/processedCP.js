
module.exports = async (params) => {

    // Import clipboard text
    const clipboardText = await params.quickAddApi.utility.getClipboard();

    // Split into lines
    const lines = clipboardText.split('\n');

    // Process lines
    const processedLines = lines
        .map(line => {
            let trimmed = line.trim();
            console.log(trimmed);
            if (trimmed.startsWith('**')) {
                trimmed = trimmed.replace(/^\*\*/, '##### ');
            }
            return trimmed.replace(/\*\*/g, ''); // Remove remaining **
        })
        .filter(line => line.length > 0); // Remove empty lines

    // Join back together
    const outputText = processedLines.join('\n');

    // Insert into the current note at the cursor position
    await params.quickAddApi.utility.setClipboard(outputText);
}