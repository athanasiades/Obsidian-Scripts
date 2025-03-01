

module.exports = async (params) =>  {
    
    const filepath = params.variables["subsection_on_page"]
    if (filepath != "") {
        switch(filepath){
            case "Read a Book"]:
                await params.quickAddApi.executeChoice('Log Learning');
                break;
            case "Weighted Myself":
                await params.quickAddApi.executeChoice('Log Weight');
                break;
            case "walk an hour":
                await params.quickAddApi.executeChoice('Log Exercise');
                break;
            case "Zsuzsi": 
                await params.quickAddApi.executeChoice('Log Time with Zsuzsi');
                break;
            case "Dimitri": 
                await params.quickAddApi.executeChoice('Log Time with Dimitri');
                break;
            case "Alex": 
                await params.quickAddApi.executeChoice('Log Time with Alex');
            break;  
            case "Mother": 
                await params.quickAddApi.executeChoice('Log Time with Mother');
            break;  
            case "Father":
                await params.quickAddApi.executeChoice('Log Time with Father'); 
            break;  
            case "Stefano": 
                await params.quickAddApi.executeChoice('Log Time with Stefano');
            break;  
            case "Niko_Lioni": 
                await params.quickAddApi.executeChoice('Log Time with Niko_Lioni');
            break;  
            case "Thia": 
                await params.quickAddApi.executeChoice('Log Time with Thia');
            break;  
            case "Joe": 
                await params.quickAddApi.executeChoice('Log Time with Joe');
            break;  
            case "Lee": 
                await params.quickAddApi.executeChoice('Log Time with Lee');
            break;  
            case "Daniel": 
                await params.quickAddApi.executeChoice('Log Time with Daniel');
            break;  
            case "Chris": 
                await params.quickAddApi.executeChoice('Log Time with Chris');
            break;  
            case "Review Credit Cards":
                await params.quickAddApi.executeChoice('Log Monthly Expenses');
            break;  
            case "Review Retirement":
                await params.quickAddApi.executeChoice('Log Retirement Data'); 
            break;
        }
        
    }
    
 

};
