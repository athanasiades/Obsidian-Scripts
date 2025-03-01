

module.exports = async (params) => { 

const scriptName = "timeDuration";
console.log("Starting "+ scriptName +" ...");
const lst_str = await params.quickAddApi.utility.getClipboard();
const lst_elements_arr =  lst_str.split(" - ");
const srtDateTime = moment(lst_elements_arr[2],"YYYY-MM-DD HH:mm");
const endDateTime = moment();
const duration = moment.duration(endDateTime.diff(srtDateTime));
params.variables["newLine"] = lst_str + endDateTime.format("YYYY-MM-DD HH:mm")+" - "+duration.format("hh:mm");

console.log("Completed "+ scriptName );

};




