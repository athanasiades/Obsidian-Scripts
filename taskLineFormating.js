module.exports = async (params) =>  {
    const line = await params.quickAddApi.utility.getClipboard();
    const dueDateFirstLine  = line.substr(line.length-10,10).concat(" ",line);
    console.log(dueDateFirstLine);

}