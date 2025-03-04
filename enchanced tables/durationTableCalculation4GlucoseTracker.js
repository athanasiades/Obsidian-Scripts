module.exports = async (params) => {
    const { quickAddApi, obsidian, app } = params;
    const tm = app.plugins.plugin['enhanced-tables'].tableManager;
    const fc = app.workspace.getActiveViewOfType(obsidian.MarkdownView)?.data;
    const tblIdx = 2;
    let tl = tm.readTableLines(fc, tblIdx);
    const numRows = tl.length;
    let row = [];
    let dur = 0;
    for(i=0; i<numRows;i++){
        row = tm.readline(fc, i, tblIdx);
        console.log("Row: "+i+" BEFORE: "+row);
        dur = moment(row[1],"HH:mm").diff(moment(row[6],"HH:mm"));

        if (dur<0){
            dur = moment(row[1], "HH:mm").add(row[6].split(":")[0],'hours');
            dur = dur.add(row[6].split(":")[1], 'minutes');
            dur = dur.subtract(24,'hours');
        }
        row[7] = dur.format("HH:mm");
        console.log("Row: " + i + " AFTER: " + row);
        tm.modifyLine(fc,i,row,2);
    }
}