module.exports = async (params) =>  {
    const tsk = await params.quickAppApi.utility.getClipboard();
    console.log(tsk);
    let completedTsk = tsk.replace("[ ]","[x]");
    console.log(completedTsk);
    let finalCompletedTsk = completedTsk + " " + "" + " " + moment().now().format('YYYY-MM-DD H:mm');
    console.log(finalCompletedTsk);
    params.variables["finalCompletedTsk"] = finalCompletedTsk;
    //await params.quickAddApi.executeChoice('Move Completed Task at the End');
}