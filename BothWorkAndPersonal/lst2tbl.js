module.exports = async (params) => { 
    let header_str_lst = new Array();
    let row_str;
    let table_str;
    //console.log("Starting...");
    
    // get the list from the clipboard. 
    const lst_str = await params.quickAddApi.utility.getClipboard();
    
    //split the elements on the line break. The function assumes no bullet characters.
    const lst_elements_arr =  lst_str.split("\n");

    // capture the headers of the table and calculate the number of columns   
    let i = 0;
    let cap_str = await col_header_str(params, i)
    while(cap_str != "") {
        header_str_lst.push(cap_str);
        i++;
        cap_str = await col_header_str(params, i);
    }
    // number of columns
    const num_col_int = i;
    ////console.log("num_col_int: "+num_col_int ); // DEBUG
    //console.log("header_str_lst: "+header_str_lst ); // DEBUG
    // START CONSTRUCTING THE TABLE
    // add the headers first
    table_str = "|"+header_str_lst.slice(0,num_col_int).join("|")+"|\n";
    //console.log("table_str: "+table_str ); // DEBUG

    // header seperator
    table_str =  table_str+"|---".repeat(num_col_int) +"|\n";
    //console.log("table_str: "+table_str ); // DEBUG
    
    // add the rows  
    for (let j = 0; j < lst_elements_arr.length; j = j +num_col_int){
        //row_str = row_assembly_str(lst_elements_arr, num_col_int, j);
        ////console.log("j: "+j ); // DEBUG
        ////console.log("lst_elements_arr: "+lst_elements_arr ); // DEBUG
        ////console.log("lst_elements_arr: "+j +" "+lst_elements_arr[j] ); // DEBUG
        ////console.log("lst_elements_arr.length: "+lst_elements_arr.length ); // DEBUG 
        ////console.log("lst_elements_arr slice: "+lst_elements_arr.slice(6,j+num_col_int).toString() ); // DEBUG 
        ////console.log("lst_elements_arr slice join: "+lst_elements_arr.slice(j,j+num_col_int).join("|") ); // DEBUG 
        table_str = table_str +"|"+lst_elements_arr.slice(j,j+num_col_int).join("|")+"|\n" ;
    }

    // print the final table pashed to the capture
    ////console.log("table_str: "+table_str ); // DEBUG
    params.variables["table_str"] = table_str ;
    //console.log("final table_str: "+params.variables["table_str"] ); // DEBUG
};

// assembles the row
/*
function row_assembly_str(lst_arr, range_len_int, pos_int){
    //console.log("lst_arr: "+lst_arr ); // DEBUG
    //console.log("range_len_int: "+range_len_int ); // DEBUG
    //console.log("pos_int: "+pos_int ); // DEBUG
    //console.log("list_arr slice: "+lst_arr.slice(pos_int,range_len_int) ); // DEBUG
    
    const row_ass = lst_arr.slice(pos_int,range_len_int).join("|");
   
    return "|"+row_ass+"|\n";
}*/

/* NOT NEEDED
async function num_cols_int(params) {
    let nc = await params.quickAddApi.inputPrompt("Number of columns?");
    if(nc < 1) {
        nc =1;
    }
    return nc;
}
*/

// Capturs the headers on the table one at the time.
// function warrantees an output
async function col_header_str(params, num_col) {
    let header_str = await params.quickAddApi.inputPrompt("What is the header for column "+ num_col+"?");
    if (!header_str){
        header_str="";
    }
    return  header_str;

}