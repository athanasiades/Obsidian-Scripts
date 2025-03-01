
//import {who,setParams } from './utilityFunctions';

module.exports = async (params) =>  {


const producer = await params.who(params,params.variables["people"], false);
const consumer = await params.who(params,params.variables["people"], false);
const result = await params.who(params,params.variables["outcomeThis"], true);
params.setParams(params,producer,consumer,result);
}




