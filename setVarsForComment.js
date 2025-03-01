module.exports = async (params) =>  {
        
    let tskParts = params.variables["tasks"].split(" => ");

    let logString = " - \<font color=\"#00BFFF\"\>" + moment().format('YYYY-MM-DD H:mm') + " UPDATE:\<\/font\> "+ tskParts[0].slice(39,tskParts[0].length-7)
                       +" => "+tskParts[2].slice(22,tskParts[2].length-7) +" => "+tskParts[1]+" =>  \<font color=\"#00BFFF\"\> "+params.variables["choosenStatus"]+" \<\/font\> =>  ";

    //params.variables["tasks"] = tsk;

    //return logString;
    //const r = await params.quickAddApi.executeChoice('Log update');
}
