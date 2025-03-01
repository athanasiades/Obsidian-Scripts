

module.exports = async (params) =>  {
    let input = "";
    const capture =  await params.quickAddApi.suggester([ "Mental Health", "Physical Health", "Family Contributions", "Relationships", "Wealth"]
        , ["m","p","f","r","w"]);
    switch(capture){
        case "m":
            await params.quickAddApi.executeChoice('capture log habit Mental Health');
            break;
        case "p":
            await params.quickAddApi.executeChoice('capture log habit physical health');
            break;
        case "f":
            await params.quickAddApi.executeChoice('capture log habit Family Contributrion');
            break;
        case "r":
            await params.quickAddApi.executeChoice('capture log habit Relationships');
            break;
        case "w":
            await params.quickAddApi.executeChoice('capture log habit wealth');
            break;    
    }

};
