// =============================================================================
// processedCP.js
// QuickAdd Macro Script
// -----------------------------------------------------------------------------
// PURPOSE:
//   Cleans and reformats clipboard text copied from an external source
//   (e.g., a ChatGPT response or formatted document) by converting bold
//   Markdown headers (**text**) into Obsidian heading syntax (#####) and
//   stripping all remaining ** markers.
//
// BEHAVIOR:
//   - Reads clipboard content and splits into lines
//   - For each line: trims whitespace, converts leading "**" to "###### "
//     (h5 heading), then strips any remaining "**" bold markers
//   - Removes empty lines from the output
//   - Writes the cleaned text back to the clipboard
//
// USAGE:
//   Trigger via a QuickAdd Macro. Copy formatted text to clipboard first,
//   run the macro, then paste the cleaned output into your note.
//
// INPUTS:  Clipboard text — formatted text with **bold** markers
// OUTPUTS: Clipboard — cleaned text with headings and bold markers normalized
// =============================================================================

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
