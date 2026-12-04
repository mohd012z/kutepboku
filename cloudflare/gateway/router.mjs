// Standalone staging router; no external AI dependency.
export const menu={inline_keyboard:[[{text:"Search",callback_data:"m:search"},{text:"Help",callback_data:"m:help"}],[{text:"Status",callback_data:"m:status"}]]};
export function route(input){
 const text=String(input||"").trim();
 const command=text.split(/\s+/)[0].split("@")[0].toLowerCase();
 if(["/start","/menu","m:menu"].includes(command))return {text:"MSASoup — standalone menu",reply_markup:menu};
 if(["/help","m:help"].includes(command))return {text:"Use /search followed by a topic. Search is not yet connected in this staging router.",reply_markup:menu};
 if(["/search","m:search"].includes(command))return {text:"Search provider pending integration.",reply_markup:menu};
 if(["/status","m:status"].includes(command))return {text:"Standalone router active. Live transport and search not verified.",reply_markup:menu};
 return {text:"Use /menu to select a function.",reply_markup:menu};
}
export function authorized(ids,actor){return Number.isSafeInteger(actor)&&String(ids||"").split(",").map(x=>x.trim()).filter(x=>/^\d+$/.test(x)).includes(String(actor));}
