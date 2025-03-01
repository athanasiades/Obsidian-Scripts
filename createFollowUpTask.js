
module.exports = async (params) =>  {
    let fut = "";
    const followUp = params.variables["choosenStatus"];
    console.log("followUp = "+followUp);
    if (followUp != "DONE" || followUp != "CANCELLED"  ) {
        const tsk = params.variables["tasks"] ;
        console.log("tsk = "+tsk);
        let idx = tsk.lastIndexOf("=> on");
        
        fut = "\\n \<font color=\"#FF0000\"\> FOLLOW UP \<\/font\>"+tsk.slice(6,idx+6) ;
        let fut2 = await params.quickAddApi.wideInputPrompt("Is this OK?",fut, fut);
        await params.quickAddApi.executeChoice('Print Follow Up',{followUpTsk:fut2}); 
    }
    console.log("follow up Task = "+fut);
    console.log("Exiting createFollowUpTask");
}
