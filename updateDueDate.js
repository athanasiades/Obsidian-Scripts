module.exports = async (params) =>  {
    const line = await params.quickAddApi.utility.getClipboard();
    const dueDateFirstLine  = line.substr(line.length-10,10) + line.slice(line.indexOf("]")+1);
    console.log(dueDateFirstLine);
    params.variables["dueDateFirstLine"] = dueDateFirstLine ;

}