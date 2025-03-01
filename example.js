module.exports=async e=>{
    console.log("Starting..."),console.log(e);
    const o=e.app.workspace.getActiveFile();
    if(!o) return void new Notice("No active file.");
    console.log("Found active file: ",o.basename);
    const a=e.app.metadataCache.getFileCache(o).headings;
    if(!a)return void new Notice(`No headers in file ${o.name}`);
    console.log("Found headings in active file: ",a);
};