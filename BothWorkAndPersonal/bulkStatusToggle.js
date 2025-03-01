module.exports = async (params) => {
    // Read clipboard content
    let selectedText = await params.quickAddApi.utility.getClipboard();
    console.log(" Selected Text \n \n " + selectedText);
    if (!selectedText) {
        await params.quickAddApi.infoDialog("No text selected!");
        return;
    }
    const transformedText = [];
    const taskList = selectedText.split("\n");
    taskList.forEach(task => {
        console.log("pending: " + task.match(/- \[ \]/g) + " done: " + task.match(/- \[x\]/g) + " cancelled: " + task.match(/- \[-\]/g));
        if (task.match(/- \[ \]/g) !== null) {
            transformedText[transformedText.length] = task.replace(/- \[ \]/g, "- [x]") + "✅" + moment().format("YYYY-MM-DD");
        } else if (task.match(/- \[x\]/g) !== null) {
            transformedText[transformedText.length] = (task.replace(/- \[x\]/g, "- [-]")).replace(/✅/g, "❌" );
        } else if (task.match(/- \[-\]/g) !== null) {
            transformedText[transformedText.length] = (task.replace(/- \[-\]/g, "- [ ]")).replace(/❌\s{0,3}\d{4}-\d{2}-\d{2}/g, "");
        }
    }); 

    // Write the transformed text back to clipboard
    // Replace the selected text with the modified text
    await params.quickAddApi.utility.setClipboard(transformedText.join("\n"));

    console.log("Checkboxes updated and copied to clipboard!");
}


