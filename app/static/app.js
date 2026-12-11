const $=id=>document.getElementById(id);let token=localStorage.getItem("mise_token"),items=[],recipe=null,mode="login",generationRunId=0;
let pendingCooking=null;
function toast(s){let t=$("toast");t.textContent=s;t.classList.add("show");setTimeout(()=>t.classList.remove("show"),2600)}
let loaderInterval=null,loaderIndex=0;
const loaderMessages={
 ingredients:["Cooking up your options.","Groq is creating recipes from the ingredients you entered."],
 search:["Making this recipe yours.","Groq is adapting the selected recipe. Nutrition is calculated separately."],
 single:["Preparing your recipe.","Groq is creating your selected dish."]
};
function showCookingLoader(kind="ingredients"){
 const el=$("cookingLoader");if(!el)return;
 const message=loaderMessages[kind]||loaderMessages.ingredients;
 $("loaderTitle").textContent=message[0];$("loaderMessage").textContent=message[1];
 el.classList.remove("hidden");document.body.classList.add("loading-open");
}
function hideCookingLoader(){const el=$("cookingLoader");if(el)el.classList.add("hidden");document.body.classList.remove("loading-open");if(loaderInterval){clearInterval(loaderInterval);loaderInterval=null}}

async function api(path,opt={},retried=false){let h={...(opt.headers||{})};if(token)h.Authorization="Bearer "+token;if(opt.body)h["Content-Type"]="application/json";const isAiRequest=/\/(?:recipes\/(?:generate|generate-options|chat)|discovery\/recipes\/.+\/generate)$/.test(path);const controller=opt.signal?null:new AbortController();const timer=controller?setTimeout(()=>controller.abort(),isAiRequest?48000:20000):null;try{let r=await fetch(path,{...opt,headers:h,credentials:"same-origin",...(controller?{signal:controller.signal}:{})});if(r.status===401&&!retried&&token&&!path.startsWith("/api/auth/")){const rr=await fetch("/api/auth/refresh",{method:"POST",credentials:"same-origin"});if(rr.ok){const rd=await rr.json();token=rd.access_token;localStorage.setItem("mise_token",token);return await api(path,opt,true)}}let d=await r.json().catch(()=>({}));if(!r.ok){let detail=d.detail??d.message??"Something went wrong.";if(typeof detail==="object")detail=detail.message||JSON.stringify(detail);const error=new Error(String(detail));error.status=r.status;error.path=path;throw error}return d}catch(error){if(error.name==="AbortError")throw new Error("This is taking longer than expected. Please try again; your sign-in and saved data are unchanged.");throw error}finally{if(timer)clearTimeout(timer)}}
function esc(s){return String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]))}

function inlineMarkdown(value){
 let out=esc(value);
 out=out.replace(/`([^`]+)`/g,'<code>$1</code>');
 out=out.replace(/\*\*(.+?)\*\*/g,'<strong>$1</strong>');
 out=out.replace(/__(.+?)__/g,'<strong>$1</strong>');
 out=out.replace(/(?<!\*)\*([^*\n]+)\*(?!\*)/g,'<em>$1</em>');
 return out;
}
function renderMarkdown(source){
 const lines=String(source??"").replace(/\r/g,"").split("\n");
 const out=[];let paragraph=[],listType=null,listItems=[],inCode=false,codeLines=[];
 const flushParagraph=()=>{if(paragraph.length){out.push(`<p>${paragraph.map(inlineMarkdown).join("<br>")}</p>`);paragraph=[]}};
 const flushList=()=>{if(listItems.length){const tag=listType||"ul";out.push(`<${tag}>${listItems.map(x=>`<li>${inlineMarkdown(x)}</li>`).join("")}</${tag}>`);listItems=[];listType=null}};
 const isTableSep=line=>/^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+\|?\s*$/.test(line);
 for(let i=0;i<lines.length;i++){
  const line=lines[i],trim=line.trim();
  if(trim.startsWith("```")){flushParagraph();flushList();if(inCode){out.push(`<pre><code>${esc(codeLines.join("\n"))}</code></pre>`);codeLines=[];inCode=false}else inCode=true;continue}
  if(inCode){codeLines.push(line);continue}
  if(!trim){flushParagraph();flushList();continue}
  if(i+1<lines.length && trim.includes("|") && isTableSep(lines[i+1].trim())){
   flushParagraph();flushList();const cells=row=>row.trim().replace(/^\|/,'').replace(/\|$/,'').split('|').map(x=>x.trim());
   const heads=cells(trim);i+=2;const rows=[];
   while(i<lines.length&&lines[i].trim().includes('|')&&lines[i].trim()){rows.push(cells(lines[i]));i++}i--;
   out.push(`<div class="ai-table-wrap"><table><thead><tr>${heads.map(x=>`<th>${inlineMarkdown(x)}</th>`).join("")}</tr></thead><tbody>${rows.map(row=>`<tr>${heads.map((_,j)=>`<td>${inlineMarkdown(row[j]||"")}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`);continue;
  }
  const heading=trim.match(/^(#{1,4})\s+(.+)$/);
  if(heading){flushParagraph();flushList();const level=Math.min(4,heading[1].length);out.push(`<h${level}>${inlineMarkdown(heading[2])}</h${level}>`);continue}
  if(/^([-*_])\1\1+$/.test(trim)){flushParagraph();flushList();out.push('<hr>');continue}
  const quote=trim.match(/^>\s?(.*)$/);if(quote){flushParagraph();flushList();out.push(`<blockquote>${inlineMarkdown(quote[1])}</blockquote>`);continue}
  const ol=trim.match(/^\d+[.)]\s+(.+)$/),ul=trim.match(/^[-*+]\s+(.+)$/);
  if(ol||ul){flushParagraph();const nextType=ol?"ol":"ul";if(listType&&listType!==nextType)flushList();listType=nextType;listItems.push((ol||ul)[1]);continue}
  flushList();paragraph.push(trim);
 }
 if(inCode)out.push(`<pre><code>${esc(codeLines.join("\n"))}</code></pre>`);flushParagraph();flushList();
 return `<div class="ai-markdown">${out.join("")}</div>`;
}
function authMode(nextMode){
 const selected=nextMode==="register"?"register":"login";
 mode=selected;
 $("authForm").dataset.authMode=selected;
 $("loginTab").classList.toggle("selected",selected==="login");
 $("registerTab").classList.toggle("selected",selected==="register");
 $("nameWrap").classList.toggle("hidden",selected!=="register");
 $("name").required=selected==="register";
 $("password").autocomplete=selected==="login"?"current-password":"new-password";
 $("password").minLength=selected==="register"?10:1;
 $("password").placeholder=selected==="register"?"At least 10 characters, with a letter and number":"Your password";
 $("authTitle").textContent=selected==="login"?"Come on in.":"Make yourself at home.";
 $("authSub").textContent=selected==="login"?"Sign in to save your recipes and make every meal yours.":"Create your account and start your personal cookbook.";
 $("authSubmit").textContent=selected==="login"?"Sign in ↗":"Create my account ↗";
 $("authForm").classList.remove("hidden");
 $("recoveryForm").classList.add("hidden");
 $("forgotLinkWrap").classList.toggle("hidden", selected==="register");
 $("loginTab").classList.remove("hidden");$("registerTab").classList.remove("hidden");
 $("authError").textContent="";
}
$("loginTab").type="button";
$("registerTab").type="button";
$("loginTab").addEventListener("click",()=>authMode("login"));
$("registerTab").addEventListener("click",()=>authMode("register"));
authMode("login");
$("authForm").addEventListener("submit",async e=>{
 e.preventDefault();
 const selected=$("authForm").dataset.authMode==="register"?"register":"login";
 const button=$("authSubmit");
 button.disabled=true;
 $("authError").textContent="";
 const body={
  email:$("email").value.trim().toLowerCase(),
  password:$("password").value
 };
 if(selected==="register") body.name=$("name").value.trim();
 try{
  const endpoint=selected==="register"?"/api/auth/register":"/api/auth/login";
  const result=await api(endpoint,{method:"POST",body:JSON.stringify(body)});
  if(!result.access_token) throw new Error("The server did not return an access token.");
  token=result.access_token;
  localStorage.setItem("mise_token",token);
  await boot();
  if(selected==="register" && result.recovery_code){
   $("recoveryCodeValue").textContent=result.recovery_code;
   $("recoveryCodeModal").classList.remove("hidden");
  }
 }catch(error){
  $("authError").textContent=error.message||"Unable to authenticate. Please try again.";
 }finally{
  button.disabled=false;
 }
});
function showRecoveryForm(){
 mode="forgot";$("authTitle").textContent="Let's get you back in.";
 $("authSub").textContent="Use the one-time recovery code you saved when creating your account.";
 $("authForm").classList.add("hidden");$("recoveryForm").classList.remove("hidden");
 $("forgotLinkWrap").classList.add("hidden");$("loginTab").classList.add("hidden");$("registerTab").classList.add("hidden");
 $("authError").textContent="";$("recoveryEmail").value=$("email").value.trim();
 $("recoveryEmail").focus();
}
$("forgotLink").addEventListener("click",showRecoveryForm);
$("backToLogin").addEventListener("click",()=>authMode("login"));
$("recoveryForm").addEventListener("submit",async e=>{
 e.preventDefault();$("authError").textContent="";
 const btn=$("recoverSubmit");btn.disabled=true;
 try{
  await api("/api/auth/recover",{method:"POST",body:JSON.stringify({
   email:$("recoveryEmail").value.trim().toLowerCase(),
   recovery_code:$("recoveryCode").value.trim(),
   new_password:$("recoveryNewPassword").value
  })});
  $("recoveryForm").reset();authMode("login");
  $("authError").textContent="Password reset. You can now sign in with your new password.";
 }catch(err){$("authError").textContent=err.message}
 finally{btn.disabled=false}
});
$("copyRecoveryCode").addEventListener("click",async()=>{
 try{await navigator.clipboard.writeText($("recoveryCodeValue").textContent);toast("Recovery code copied. Store it safely.");}
 catch(e){toast("Select and copy the recovery code manually.")}
});
$("closeRecoveryCode").addEventListener("click",()=>$("recoveryCodeModal").classList.add("hidden"));

// Responsive, collapsible sidebar. Desktop collapse preference persists locally;
// on phones the same control opens/closes the navigation drawer.
const sidebar=$("appSidebar"), sidebarToggle=$("sidebarToggle");
const savedSidebarState=localStorage.getItem("mise_sidebar_collapsed")==="true";
if(savedSidebarState && window.matchMedia("(min-width: 701px)").matches) document.querySelector(".shell").classList.add("sidebar-collapsed");
function updateSidebarToggle(){
 const mobile=window.matchMedia("(max-width: 700px)").matches;
 const expanded=mobile?sidebar.classList.contains("mobile-nav-open"):!document.querySelector(".shell").classList.contains("sidebar-collapsed");
 sidebarToggle.setAttribute("aria-expanded",String(expanded));
 sidebarToggle.setAttribute("aria-label",mobile?(expanded?"Close navigation":"Open navigation"):(expanded?"Collapse navigation":"Expand navigation"));
 sidebarToggle.title=mobile?(expanded?"Close navigation":"Open navigation"):(expanded?"Collapse navigation":"Expand navigation");
 sidebarToggle.textContent=mobile?(expanded?"×":"☰"):(expanded?"⇤":"☰");
}
sidebarToggle.addEventListener("click",()=>{
 if(window.matchMedia("(max-width: 700px)").matches){
  sidebar.classList.toggle("mobile-nav-open");
 }else{
  document.querySelector(".shell").classList.toggle("sidebar-collapsed");
  localStorage.setItem("mise_sidebar_collapsed",String(document.querySelector(".shell").classList.contains("sidebar-collapsed")));
 }
 updateSidebarToggle();
});
window.addEventListener("resize",updateSidebarToggle,{passive:true});
sidebar.querySelectorAll(".nav").forEach(button=>button.addEventListener("click",()=>{
 if(window.matchMedia("(max-width: 700px)").matches){sidebar.classList.remove("mobile-nav-open");updateSidebarToggle();}
}));
updateSidebarToggle();

// Per-user ingredient price overrides
let budgetPriceRows=[];
function renderPriceRows(){
 $("ingredientPriceList").innerHTML=budgetPriceRows.slice(0,18).map(x=>`<div class="ingredient-price-row"><span>${esc(x.name)}</span><b>₹${Number(x.price).toFixed(2)} / ${esc(x.reference_quantity)} ${esc(x.reference_unit)}</b><small>${x.price_source==="user_adjusted"?"Your price":"Reference estimate"}</small></div>`).join("");
}
async function loadBudgetPrices(){
 const data=await api("/api/budget/prices");budgetPriceRows=data.prices||[];
 $("priceIngredient").innerHTML=budgetPriceRows.map(x=>`<option value="${esc(x.key)}">${esc(x.name)}</option>`).join("");
 updatePriceEditor();renderPriceRows();
}
function updatePriceEditor(){
 const row=budgetPriceRows.find(x=>x.key===$("priceIngredient").value);if(!row)return;
 $("priceAmount").value=Number(row.price).toFixed(2);
 $("priceReferenceQuantity").value=row.reference_quantity||1;
 $("priceReferenceUnit").textContent=row.reference_unit;
 $("priceCurrentInfo").textContent=`Typical reference: ₹${Number(row.reference_price).toFixed(2)} (planning range ₹${Number(row.reference_price_low??row.reference_price).toFixed(2)}–₹${Number(row.reference_price_high??row.reference_price).toFixed(2)}) per ${row.reference_quantity} ${row.reference_unit}. ${row.price_source==="user_adjusted"?"Your saved exact price is active.":"Using indicative reference estimate."}`;
}
$("manageIngredientPrices").addEventListener("click",async()=>{
 try{await loadBudgetPrices();$("ingredientPricesModal").classList.remove("hidden");$("priceIngredient").focus()}catch(err){toast(err.message)}
});
$("closeIngredientPrices").addEventListener("click",()=>$("ingredientPricesModal").classList.add("hidden"));
$("ingredientPricesModal").addEventListener("click",e=>{if(e.target===$("ingredientPricesModal"))$("ingredientPricesModal").classList.add("hidden")});
$("priceIngredient").addEventListener("change",updatePriceEditor);
$("ingredientPriceForm").addEventListener("submit",async e=>{
 e.preventDefault();const key=$("priceIngredient").value,row=budgetPriceRows.find(x=>x.key===key),btn=$("saveIngredientPrice");if(!row)return;
 btn.disabled=true;
 try{
  await api(`/api/budget/prices/${encodeURIComponent(key)}`,{method:"PUT",body:JSON.stringify({price:Number($("priceAmount").value),reference_quantity:Number($("priceReferenceQuantity").value),reference_unit:row.reference_unit})});
  await loadBudgetPrices();toast("Your ingredient price has been saved.");
 }catch(err){toast(err.message)}finally{btn.disabled=false}
});
$("resetIngredientPrice").addEventListener("click",async()=>{
 const key=$("priceIngredient").value;
 try{await api(`/api/budget/prices/${encodeURIComponent(key)}`,{method:"DELETE"});await loadBudgetPrices();toast("Reference price restored.")}catch(err){toast(err.message)}
});

async function boot(){
 if(!token){$("auth").classList.remove("hidden");return}
 let u;
 // Only the identity endpoint can invalidate a session. Errors in Cookbook,
 // profile, meal planning, or recipe discovery must never erase a valid token.
 try{u=await api("/api/me")}catch(e){
  if(e.status===401||e.status===403){
   token=null;localStorage.removeItem("mise_token");
   $("auth").classList.remove("hidden");
   $("authError").textContent="Your session expired. Please sign in again.";
   return;
  }
  // A network/server error is not an authentication failure. Keep the signed-in
  // shell visible and preserve the token; never redirect to sign-in on layout changes.
  $("auth").classList.add("hidden");
  toast("Couldn't reach Mise right now. Check that the server is running, then reload.");
  console.error("Mise session check failed without an authentication response:",e);
  return;
 }
 $("profileName").textContent=u.name||"";$("profileEmail").textContent=u.email||"";$("avatar").textContent=(u.name||"M")[0].toUpperCase();$("auth").classList.add("hidden");
 const safeLoad=async(label,fn)=>{try{await fn()}catch(e){console.error(`Mise ${label} load failed:`,e);toast(`${label} couldn't be loaded. Your session is still active.`)}};
 await safeLoad("Cookbook",loadSaved);
 await safeLoad("cooking session",loadLatestCooking);
 await safeLoad("profile",loadProfileView);
 await safeLoad("recipe discovery",renderCatalogue);
}

function openUserSettings(){
 $("settingsName").textContent=$("profileName").textContent;
 $("settingsEmail").textContent=$("profileEmail").textContent;
 $("settingsAvatar").textContent=$("avatar").textContent;
 $("settingsError").textContent="";
 $("changePasswordForm").reset();
 $("settingsModal").classList.remove("hidden");
 $("currentPassword").focus();
}
$("openSettings").addEventListener("click",openUserSettings);
$("closeSettings").addEventListener("click",()=>$("settingsModal").classList.add("hidden"));
$("settingsModal").addEventListener("click",e=>{if(e.target===$("settingsModal"))$("settingsModal").classList.add("hidden")});
document.addEventListener("keydown",e=>{if(e.key==="Escape"){["settingsModal","deleteAccountModal","recoveryCodeModal"].forEach(id=>$(id)?.classList.add("hidden"))}});
$("changePasswordForm").addEventListener("submit",async e=>{
 e.preventDefault();$("settingsError").textContent="";
 const current=$("currentPassword").value,newPass=$("newPassword").value;
 if(newPass!==$("confirmPassword").value){$("settingsError").textContent="The new passwords do not match.";return}
 if(newPass.length<10||!/[A-Za-z]/.test(newPass)||!/[0-9]/.test(newPass)){$("settingsError").textContent="Use at least 10 characters, including a letter and a number.";return}
 const button=$("savePassword");button.disabled=true;
 try{await api("/api/account/change-password",{method:"POST",body:JSON.stringify({current_password:current,new_password:newPass})});$("settingsModal").classList.add("hidden");token=null;localStorage.removeItem("mise_token");window.location.reload()}
 catch(err){$("settingsError").textContent=err.message}
 finally{button.disabled=false}
});
async function signOut(){
 try{if(token)await api("/api/auth/logout",{method:"POST"})}catch(e){}
 token=null;localStorage.removeItem("mise_token");window.location.reload();
}
$("logout").addEventListener("click",signOut);
$("settingsLogout").addEventListener("click",signOut);
$("generateRecoveryCode").addEventListener("click",async()=>{
 const btn=$("generateRecoveryCode");btn.disabled=true;
 try{const data=await api("/api/account/recovery-code",{method:"POST"});$("recoveryCodeValue").textContent=data.recovery_code;$("recoveryCodeModal").classList.remove("hidden");}
 catch(err){toast(err.message)}
 finally{btn.disabled=false}
});
$("openDeleteAccount").addEventListener("click",()=>{
 $("settingsModal").classList.add("hidden");$("deleteAccountForm").reset();$("deleteAccountError").textContent="";
 $("deleteAccountModal").classList.remove("hidden");$("deleteAccountPassword").focus();
});
$("closeDeleteAccount").addEventListener("click",()=>$("deleteAccountModal").classList.add("hidden"));
$("deleteAccountModal").addEventListener("click",e=>{if(e.target===$("deleteAccountModal"))$("deleteAccountModal").classList.add("hidden")});
$("deleteAccountForm").addEventListener("submit",async e=>{
 e.preventDefault();$("deleteAccountError").textContent="";
 if($("deleteAccountConfirm").value!=="DELETE"){$("deleteAccountError").textContent="Type DELETE exactly to confirm.";return}
 const btn=$("confirmDeleteAccount");btn.disabled=true;
 try{
  await api("/api/account",{method:"DELETE",body:JSON.stringify({password:$("deleteAccountPassword").value,confirmation:"DELETE"})});
  token=null;localStorage.removeItem("mise_token");window.location.reload();
 }catch(err){$("deleteAccountError").textContent=err.message}
 finally{btn.disabled=false}
});

function add(v){v=v.trim().toLowerCase();if(v&&!items.includes(v))items.push(v);$("ingredientInput").value="";renderChips()}
function renderChips(){$("chips").innerHTML=items.map((v,i)=>`<span class="chip">${esc(v)} <button data-remove="${i}">×</button></span>`).join("")+["tomato","potato","spinach","paneer"].filter(v=>!items.includes(v)).map(v=>`<button data-add="${v}">+ ${v}</button>`).join("")}
$("add").onclick=()=>add($("ingredientInput").value);$("ingredientInput").onkeydown=e=>{if(e.key==="Enter"||e.key===","){e.preventDefault();add($("ingredientInput").value)}};
$("chips").onclick=e=>{let a=e.target.closest("[data-add]"),r=e.target.closest("[data-remove]");if(a)add(a.dataset.add);if(r){items.splice(+r.dataset.remove,1);renderChips()}};
document.querySelectorAll("[data-mood]").forEach(button=>button.addEventListener("click",()=>{const field=$("recipeMood");const text=button.dataset.mood;field.value=field.value.trim()?field.value.trim()+"; "+text:text;field.focus()}));
let discoveryPage=1, discoveryPages=1, discoveryTimer=null, discoveryFiltersLoaded=false;
const discoveryPageSize=12;
function discoveryQuery(){
 const params=new URLSearchParams({
  q:$("catalogueSearch").value.trim(),
  cuisine:$("catalogueCuisine").value||"all",
  diet:$("catalogueDiet").value||"all",
  page:String(discoveryPage),page_size:String(discoveryPageSize)
 });
 return params.toString();
}
function populateDiscoveryFilters(filters){
 if(discoveryFiltersLoaded)return;
 const fill=(id,values,label)=>{
  const el=$(id); el.innerHTML=`<option value="all">All ${label}</option>`+
   values.map(v=>`<option value="${esc(v)}">${esc(v)}</option>`).join("");
 };
 fill("catalogueCuisine",filters.cuisines||[],"available cuisines");
 fill("catalogueDiet",filters.diets||[],"available diets");
 discoveryFiltersLoaded=true;
}
async function renderCatalogue(){
 const grid=$("catalogueGrid"), status=$("catalogueStatus");
 if(!grid)return;
 grid.innerHTML='<div class="empty">Finding recipes from your collection…</div>';
 try{
  const data=await api("/api/discovery/recipes?"+discoveryQuery());
  populateDiscoveryFilters(data.filters||{});
  discoveryPages=Math.max(1,data.pages||1);
  status.textContent=`${Number(data.total||0).toLocaleString()} recipes found · Page ${data.page} of ${discoveryPages}`;
  grid.innerHTML=(data.items||[]).map((x,i)=>`<article class="catalogue-card"><div class="catalogue-art art-${i%6}"><span>${esc(x.cuisine||"Cuisine unknown")}</span><b>${esc(x.title)}</b></div><div class="catalogue-copy"><p>${esc(x.ingredients_preview||"Ingredients not available")}</p><div class="catalogue-meta"><span>${esc(x.diet||"Diet unknown")}</span><span>${esc(x.source||"Source unavailable")}</span></div>${x.is_content_complete?'<small class="discovery-quality good">Source has basic content completeness</small>':'<small class="discovery-quality warn">Source may have incomplete content</small>'}<button class="outline" data-discovery-id="${esc(x.recipe_id)}">Make this recipe with Mise ↗</button></div></article>`).join("")||'<div class="empty">No recipes found. Try another title or ingredient.</div>';
  $("cataloguePage").textContent=`Page ${data.page} of ${discoveryPages}`;
  $("cataloguePrev").disabled=data.page<=1;
  $("catalogueNext").disabled=data.page>=discoveryPages;
 }catch(e){
  status.textContent="Recipe discovery is currently unavailable.";
  grid.innerHTML=`<div class="empty">${esc(e.message||"Unable to load recipes. Check that the recipe index has been built and you are signed in.")}</div>`;
 }
}
function scheduleDiscoverySearch(reset=true){
 if(reset)discoveryPage=1;
 clearTimeout(discoveryTimer);
 discoveryTimer=setTimeout(renderCatalogue,220);
}
$("catalogueSearch").oninput=()=>scheduleDiscoverySearch();
$("catalogueCuisine").onchange=()=>scheduleDiscoverySearch();
$("catalogueDiet").onchange=()=>scheduleDiscoverySearch();
$("cataloguePrev").onclick=()=>{if(discoveryPage>1){discoveryPage--;renderCatalogue()}};
$("catalogueNext").onclick=()=>{if(discoveryPage<discoveryPages){discoveryPage++;renderCatalogue()}};
$("catalogueGrid").onclick=async e=>{
 const button=e.target.closest("[data-discovery-id]");if(!button)return;
 button.disabled=true;button.textContent="Mise is preparing this recipe…";
 const run=++generationRunId;showCookingLoader("search");
 try{
  const generated=await api("/api/discovery/recipes/"+encodeURIComponent(button.dataset.discoveryId)+"/generate",{method:"POST"});
  if(run!==generationRunId)return;
  recipe=generated;$("options").classList.add("hidden");renderRecipe(generated);
  $("result").classList.remove("hidden");$("result").scrollIntoView({behavior:"smooth"});
  toast("Your Mise recipe is ready.");
 }catch(err){toast(err.message||"Unable to prepare this recipe with Groq.")}
 finally{if(run===generationRunId)hideCookingLoader();button.disabled=false;button.textContent="Make this recipe with Mise ↗"}
};
$("generate").onclick=()=>generateOptions();
async function generateOptions(){
 if(!items.length){toast("Add at least one ingredient first.");return}
 const budgetValue=$("budgetPerPerson")?.value;
 if(budgetValue && (Number(budgetValue)<20 || Number(budgetValue)>5000)){toast("Enter a per-person meal budget between ₹20 and ₹5,000.");return}
 const run=++generationRunId,b=$("generate"),ingredientSnapshot=[...items];
 b.disabled=true;b.textContent="Finding your options…";
 $("options").classList.add("hidden");$("result").classList.add("hidden");showCookingLoader("ingredients");
 try{
  const data={ingredients:ingredientSnapshot,diet:$("diet").value,cuisine:$("cuisine").value,servings:+$("servings").value,max_minutes:+$("minutes").value,allergies:$("allergies").value.split(",").map(x=>x.trim()).filter(Boolean),mood:$("recipeMood")?.value.trim()||null,budget_per_person:$("budgetPerPerson")?.value?Number($("budgetPerPerson").value):null,budget_mode:$("budgetMode")?.value||"strict"};
  const d=await api("/api/recipes/generate-options",{method:"POST",body:JSON.stringify(data)});
  if(run!==generationRunId)return;
  renderOptions(d.recipes||[]);$("options").classList.remove("hidden");$("options").scrollIntoView({behavior:"smooth"});
  toast(`${d.count} recipe options are ready.`);
 }catch(e){if(run===generationRunId)toast(e.message)}finally{
  if(run===generationRunId){hideCookingLoader();b.disabled=false;b.innerHTML='Generate my recipe <b>↗</b>'}
 }
}
async function generateSingleRecipe(preferredDish){
 if(!items.length){toast("This curated idea has no ingredients configured.");return}
 const budgetValue=$("budgetPerPerson")?.value;
 if(budgetValue && (Number(budgetValue)<20 || Number(budgetValue)>5000)){toast("Enter a per-person meal budget between ₹20 and ₹5,000.");return}
 const run=++generationRunId,b=$("generate"),ingredientSnapshot=[...items];
 b.disabled=true;b.textContent="Preparing your recipe…";
 $("options").classList.add("hidden");$("result").classList.add("hidden");showCookingLoader("single");
 try{
  const data={ingredients:ingredientSnapshot,diet:$("diet").value,cuisine:$("cuisine").value,servings:+$("servings").value,max_minutes:+$("minutes").value,allergies:$("allergies").value.split(",").map(x=>x.trim()).filter(Boolean),mood:$("recipeMood")?.value.trim()||null,preferred_dish:preferredDish,budget_per_person:$("budgetPerPerson")?.value?Number($("budgetPerPerson").value):null,budget_mode:$("budgetMode")?.value||"strict"};
  const r=await api("/api/recipes/generate",{method:"POST",body:JSON.stringify(data)});
  if(run!==generationRunId)return;
  recipe=r;renderRecipe(r);$("result").classList.remove("hidden");$("result").scrollIntoView({behavior:"smooth"});
  toast("Your selected recipe is ready.");
 }catch(e){if(run===generationRunId)toast(e.message)}finally{
  if(run===generationRunId){hideCookingLoader();b.disabled=false;b.innerHTML='Generate my recipe <b>↗</b>'}
 }
}
function renderOptions(rows){
 $("optionsGrid").innerHTML=rows.map((r,i)=>`<article class="option-card"><small class="eyebrow">${r.source_mode==="groq"?"GENERATED WITH GROQ":"DEMO IDEA"} · OPTION ${i+1}</small><h3>${esc(r.title)}</h3><p>${esc(r.description||"")}</p><div class="catalogue-meta"><span>◷ ${(Number(r.prep_minutes)||0)+(Number(r.cook_minutes)||0)} min</span><span>${esc(r.difficulty||"Easy")}</span><span>${esc(r.cuisine||"Any")} cuisine</span></div><div class="option-ingredients">${(r.ingredients||[]).slice(0,6).map(x=>`<span>${esc(x.name)}</span>`).join("")}</div>${r.cost_estimate?`<div class="option-budget-cost"><b>₹${Number(r.cost_estimate.cost_per_serving).toFixed(2)} / serving ${r.budget_check?.status==="over_budget"?"· Above budget":r.budget_check?.status==="unverified_partial_estimate"?"· Unverified":""}</b><small>Additional shopping: ₹${Number(r.cost_estimate.additional_shopping_cost).toFixed(2)}</small></div>`:""}<button class="primary" data-option="${i}">View this recipe ↗</button></article>`).join("");
 window.currentRecipeOptions=rows;
}
$("optionsGrid").onclick=e=>{const b=e.target.closest("[data-option]");if(!b)return;recipe=window.currentRecipeOptions[+b.dataset.option];renderRecipe(recipe);$("result").classList.remove("hidden");$("result").scrollIntoView({behavior:"smooth"})};
$("optionsReset").onclick=()=>{resetGenerationWorkspace();$("generateView").scrollIntoView({behavior:"smooth"})};
function formatCostRange(low,typical,high){
 const lo=Number(low??typical??0), mid=Number(typical??0), hi=Number(high??typical??0);
 if(Math.abs(hi-lo)<0.005)return `₹${mid.toFixed(2)}`;
 return `₹${lo.toFixed(2)}–₹${hi.toFixed(2)}`;
}
function renderRecipe(r){let n=r.nutrition?.per_serving||{};let nc=r.nutrition?.confidence||{};$("recipeCard").innerHTML=`<div class="recipe-head"><div><small class="eyebrow">${r.source_mode==="groq"?"GENERATED WITH GROQ":"DEMO GENERATION"} · YOUR KITCHEN EDITION</small><h3>${esc(r.title)}</h3><p class="recipe-desc">${esc(r.description)}</p></div><div class="recipe-actions"><button class="outline" id="saveRecipe">♡ Save recipe</button><button class="primary" id="startCooking">Start cooking ↗</button><button class="outline" id="addMissingShopping">Add missing items</button><button class="outline" id="consumePantryRecipe">Update pantry stock</button><button class="outline" id="planRecipe">Plan this meal</button></div></div><div class="meta"><span>◷ ${(+r.prep_minutes||0)+(+r.cook_minutes||0)} min</span><span>♧ ${esc(r.difficulty||"Easy")}</span><span>♙ ${esc(r.servings)} servings</span><span>${esc(r.cuisine)} cuisine</span></div>${r.cost_estimate?`<section class="recipe-cost-panel"><div class="recipe-cost-heading"><div><small class="eyebrow">MISE BUDGET KITCHEN</small><h4>What this meal may cost</h4></div><span class="cost-status ${r.cost_estimate.is_complete?"complete":"partial"}">${r.cost_estimate.is_complete?(r.budget_check?.status==="over_budget"?"Above budget":"Estimated"):"Unverified · partial estimate"}</span></div><div class="recipe-cost-summary"><div><small>Total recipe cost · range</small><b>${formatCostRange(r.cost_estimate.total_recipe_cost_low,r.cost_estimate.total_recipe_cost,r.cost_estimate.total_recipe_cost_high)}</b></div><div><small>Per serving · range</small><b>${formatCostRange(r.cost_estimate.cost_per_serving_low,r.cost_estimate.cost_per_serving,r.cost_estimate.cost_per_serving_high)}</b></div><div><small>Additional shopping · range</small><b>${formatCostRange(r.cost_estimate.additional_shopping_cost_low,r.cost_estimate.additional_shopping_cost,r.cost_estimate.additional_shopping_cost_high)}</b></div></div><p class="cost-range-note">Typical estimate shown within an indicative price range. The range is a planning allowance, not a live quote.</p><div class="recipe-cost-lines">${(r.cost_estimate.items||[]).map(x=>`<div><span>${esc(x.name)} <small>${esc(x.quantity||"")}</small></span><b>${formatCostRange(x.estimated_cost_low,x.estimated_cost,x.estimated_cost_high)}</b></div>`).join("")}</div>${(r.cost_estimate.unpriced_items||[]).length?`<p class="cost-warning">Not priced: ${(r.cost_estimate.unpriced_items||[]).map(x=>esc(x.name)).join(", ")}. The displayed amount is only the priced-ingredient subtotal; the full meal cost and budget fit are unverified.</p>`:""}<p class="cost-disclaimer">${esc(r.cost_estimate.disclaimer||"")}</p></section>`:""}<div class="recipe-columns"><section><h4>What you'll need</h4>${(r.ingredients||[]).map(i=>`<div class="ingredient-row"><span>${esc(i.name)}</span><span>${esc(i.quantity||"as needed")}</span></div>`).join("")}</section><section><h4>Let's make it</h4><ol class="steps">${(r.instructions||[]).map(s=>`<li>${esc(s)}</li>`).join("")}</ol></section></div><div class="nutrition"><div class="nutrition-top"><h4>A little about your plate</h4><div class="nutrition-top-actions"><span>ESTIMATED · PER SERVING</span><button class="outline nutrition-refresh" id="refreshNutrition" type="button">Recalculate nutrition ↻</button></div></div><div class="nutrition-confidence nutrition-confidence-${esc(nc.level||"low")}"><b>${esc(nc.label||"Nutrition confidence unavailable")}</b><span>Ingredient coverage: ${r.nutrition?.ingredient_coverage_percent??r.nutrition?.coverage_percent??0}% · Nutrient data coverage: ${r.nutrition?.nutrient_value_coverage_percent??0}%</span></div><div class="nutri-grid"><div class="nutri"><b>${n.calories_kcal??n.calories??"—"}</b><small>Calories · kcal</small></div><div class="nutri"><b>${n.protein_g??"—"}g</b><small>Protein</small></div><div class="nutri"><b>${n.carbs_g??"—"}g</b><small>Carbohydrates</small></div><div class="nutri"><b>${n.fat_g??"—"}g</b><small>Fat</small></div><div class="nutri"><b>${n.fibre_g??"—"}g</b><small>Fibre</small></div><div class="nutri"><b>${n.sugar_g??"—"}g</b><small>Sugars</small></div><div class="nutri"><b>${n.sodium_mg??"—"}mg</b><small>Sodium</small></div></div><div class="intelligence-summary"><span><b>Ingredient matches:</b> ${r.nutrition?.coverage_percent??"—"}%</span><span><b>Recipe checks:</b> ${r.quality_report?.passed===false?"Review needed":"Passed basic checks"}</span><span><b>Dietary checks:</b> ${r.dietary_report?.passed===false?"Review needed":"No name-based conflicts found"}</span></div><p class="nutrition-note">${esc(r.nutrition?.note||"Approximate values only.")} Sources: ${esc((r.nutrition?.data_sources||[]).join(", ")||"No matched food records")}.</p>${(r.nutrition?.warnings||[]).length?`<ul class="nutrition-warnings">${r.nutrition.warnings.map(w=>`<li>${esc(w)}</li>`).join("")}</ul>`:""}${(r.nutrition?.ingredient_mappings||[]).length?`<details class="nutrition-details"><summary>View ingredient matches and calculation details</summary><div class="nutrition-mapping-list">${r.nutrition.ingredient_mappings.map(m=>`<div class="nutrition-mapping"><div><b>${esc(m.input||"Ingredient")}</b><small>${esc(m.matched_food||"No food match")}${m.fdc_id?` · FDC ${esc(m.fdc_id)}`:""}</small></div><div><b>${m.grams!=null?`${esc(m.grams)} g`:"Weight unknown"}</b><small>${esc(m.grams_method||m.status||"Not included")}</small></div><span><b>${esc(m.confidence_level||"low")} match</b><small>${esc(m.source||m.status||"Unmatched")}${m.match_score!=null?` · ${(Number(m.match_score)*100).toFixed(0)}% match score`:""}</small></span></div>`).join("")}</div><p class="nutrition-note">${esc(r.nutrition?.calculation_method||"")}</p></details>`:""}${(r.nutrition?.unmatched_ingredients||[]).length?`<p class="nutrition-note">No food match: ${r.nutrition.unmatched_ingredients.map(esc).join(", ")}</p>`:""}${(r.nutrition?.quantity_unresolved_ingredients||[]).length?`<p class="nutrition-note">Weight not estimated: ${r.nutrition.quantity_unresolved_ingredients.map(esc).join(", ")}</p>`:""}</div><div class="recipe-feedback"><div><small class="eyebrow">HELP MISE LEARN YOUR TASTE</small><b>Would you make this again?</b></div><div class="feedback-actions"><button class="outline" data-feedback="loved">♡ Loved it</button><button class="outline" data-feedback="liked">Liked it</button><button class="outline" data-feedback="not_for_me">Not for me</button><button class="outline" data-feedback="cooked">I cooked this</button></div></div>${r.tips?.length?`<p class="tips"><b>Little kitchen notes</b><br>${r.tips.map(esc).join("<br>")}</p>`:""}${r.adaptation_notes?.length?`<div class="nutrition-note"><b>About this adaptation:</b> ${r.adaptation_notes.map(esc).join(" · ")}</div>`:""}${r.discovery_source?`<p class="nutrition-note">Inspired by ${esc(r.discovery_source.original_title||"a retrieved recipe")} · Source: ${esc(r.discovery_source.source||"dataset")}</p>`:""}<section class="recipe-ai-chat"><small class="eyebrow">MISE AI CHEF</small><h4>Ask about this recipe</h4><p>Groq answers using this recipe's ingredients and instructions.</p><div class="recipe-ai-messages" id="recipeAiMessages"><div class="recipe-ai-message assistant">Ask me about substitutions, quantities or any cooking step.</div></div><form id="recipeAiChatForm" class="recipe-ai-form"><input id="recipeAiQuestion" maxlength="1500" required placeholder="Can I make this for two people?"><button class="primary" type="submit">Ask Mise ↗</button></form></section>`;$("saveRecipe").onclick=saveRecipe;$("startCooking").onclick=startCooking;const consume=$("consumePantryRecipe");if(consume)consume.onclick=async()=>{if(!recipe)return;if(!confirm("Update pantry quantities using this recipe? Only compatible units will be deducted."))return;try{const d=await api("/api/pantry/consume-recipe",{method:"POST",body:JSON.stringify({recipe})});toast(d.message);if(d.skipped?.length)alert("Not deducted; please review:\\n"+d.skipped.map(x=>x.name+": "+x.reason).join("\\n"));await loadPantryWorkspace()}catch(e){toast(e.message)}};const refresh=$("refreshNutrition");if(refresh)refresh.onclick=refreshRecipeNutrition}
$("recipeCard").addEventListener("click",async e=>{const b=e.target.closest("[data-feedback]");if(!b||!recipe)return;try{await api("/api/recipes/feedback",{method:"POST",body:JSON.stringify({recipe,reaction:b.dataset.feedback})});b.parentElement.querySelectorAll("button").forEach(x=>x.classList.remove("feedback-selected"));b.classList.add("feedback-selected");toast("Thanks. Mise will use this feedback.");await loadProfileView()}catch(err){toast(err.message)}});
document.addEventListener("submit",async e=>{if(e.target.id!=="recipeAiChatForm")return;e.preventDefault();const input=$("recipeAiQuestion"),messages=$("recipeAiMessages"),q=input.value.trim();if(!q||!recipe)return;const user=document.createElement("div");user.className="recipe-ai-message user";user.textContent=q;messages.appendChild(user);input.value="";const wait=document.createElement("div");wait.className="recipe-ai-message assistant";wait.textContent="Mise is thinking…";messages.appendChild(wait);const send=e.target.querySelector("button");send.disabled=true;try{const d=await api("/api/recipes/chat",{method:"POST",body:JSON.stringify({recipe,message:q})});wait.innerHTML=renderMarkdown(d.answer||"I couldn't prepare an answer.")}catch(err){wait.textContent=(err.status===401||err.status===403)?"Your session could not be verified for this request. Your saved sign-in has not been cleared; refresh and sign in only if prompted.":(err.message||"AI Chef is unavailable. Please retry.")}finally{send.disabled=false;messages.scrollTop=messages.scrollHeight}});

async function refreshRecipeNutrition(){
 const button=$("refreshNutrition");if(!recipe||!button)return;
 button.disabled=true;button.textContent="Recalculating…";
 try{
  const result=await api("/api/intelligence/analyse",{method:"POST",body:JSON.stringify({recipe})});
  recipe.nutrition=result.nutrition||{};
  renderRecipe(recipe);
  toast("Nutrition analysis updated.");
 }catch(err){button.disabled=false;button.textContent="Recalculate nutrition ↻";toast(err.message||"Nutrition could not be refreshed.")}
}
async function saveRecipe(){try{await api("/api/recipes/save",{method:"POST",body:JSON.stringify({recipe})});toast("Saved to your cookbook.");await loadSaved();$("saveRecipe").textContent="✓ Saved";$("saveRecipe").disabled=true}catch(e){toast(e.message)}}
async function loadSaved(){try{let rows=await api("/api/recipes/saved");$("savedCount").textContent=rows.length;$("savedGrid").innerHTML=rows.length?rows.map(x=>`<article class="saved-card"><small class="eyebrow">SAVED RECIPE</small><h3>${esc(x.title)}</h3><p>${new Date(x.created_at).toLocaleDateString()} · ${esc(x.recipe.cook_minutes||"—")} min cook</p><button class="outline" data-open="${x.id}">View recipe</button><button class="outline" data-delete="${x.id}">Remove</button></article>`).join(""):`<div class="empty"><b>Your cookbook is waiting.</b>Save a recipe you love and it will live here.</div>`}catch(e){}}
$("savedGrid").onclick=async e=>{let o=e.target.closest("[data-open]"),d=e.target.closest("[data-delete]");if(o){let rows=await api("/api/recipes/saved"),r=rows.find(x=>x.id===+o.dataset.open);if(r){resetGenerationWorkspace();view("generate");recipe=r.recipe;renderRecipe(recipe);$("result").classList.remove("hidden");$("result").scrollIntoView({behavior:"smooth"})}}if(d){if(!confirm("Remove this recipe from your Cookbook?"))return;await api("/api/recipes/saved/"+d.dataset.delete,{method:"DELETE"});await loadSaved();toast("Removed from your cookbook.")}};
function view(v){let s=v==="saved",p=v==="profile",k=v==="pantry",n=v==="nutrition";$("generateView").classList.toggle("hidden",s||p||k||n);$("savedView").classList.toggle("hidden",!s);$("profileView").classList.toggle("hidden",!p);$("pantryView").classList.toggle("hidden",!k);$("nutritionView").classList.toggle("hidden",!n);document.querySelectorAll(".nav").forEach(b=>b.classList.toggle("active",b.dataset.view===v));$("crumb").textContent=s?"MY COOKBOOK":p?"MY KITCHEN PROFILE":k?"SMART PANTRY":n?"NUTRITION INSIGHTS":"RECIPE STUDIO";if(s)loadSaved();if(p)loadProfileView();if(k)loadPantryWorkspace();if(n)loadNutritionDashboard()}
function resetGenerationWorkspace(){
 generationRunId++;hideCookingLoader();
 $("options").classList.add("hidden");$("result").classList.add("hidden");
 $("optionsGrid").innerHTML="";$("recipeCard").innerHTML="";
 window.currentRecipeOptions=[];recipe=null;
 const b=$("generate");if(b){b.disabled=false;b.innerHTML='Generate my recipe <b>↗</b>'}
}
document.querySelectorAll(".nav").forEach(b=>b.onclick=()=>{if(b.dataset.view==="generate")resetGenerationWorkspace();view(b.dataset.view);});
$("reset").onclick=()=>{resetGenerationWorkspace();window.scrollTo({top:0,behavior:"smooth"})};
async function loadProfileView(){
 try{
  const [prefs,insights,recs,taste]=await Promise.all([api("/api/profile/preferences"),api("/api/profile/insights"),api("/api/recommendations"),api("/api/personalisation/profile")]);
  $("profileDiet").value=prefs.diet||"No preference";
  $("cuisineChecks").querySelectorAll("input").forEach(x=>x.checked=(prefs.cuisines||[]).includes(x.value));
  $("favouriteIngredients").value=(prefs.favourite_ingredients||[]).join(", ");
  $("dislikedIngredients").value=(prefs.disliked_ingredients||[]).join(", ");
  $("statCookings").textContent=insights.completed_cookings||0;$("statFeedback").textContent=insights.feedback_count||0;$("statPositive").textContent=insights.positive_feedback||0;
  $("cookingHistory").innerHTML=(insights.recent_cookings||[]).map(x=>`<div class="history-item"><b>${esc(x.title)}</b><small>${esc(x.status)} · ${new Date(x.created_at).toLocaleDateString()}</small></div>`).join("")||'<p class="empty">Your cooking sessions will appear here.</p>';
  const ts=taste.signals||{};const cuisines=(taste.preferred_cuisines||[]).map(x=>x.name);const likes=(taste.liked_ingredients||[]).map(x=>x.name);$("tasteLearningSummary").innerHTML=`<div><b>${ts.positive_feedback||0}</b><small>Positive signals</small></div><div><b>${ts.negative_feedback||0}</b><small>Not-for-me signals</small></div><div><b>${ts.completed_cookings||0}</b><small>Completed cookings</small></div><div><b>${ts.saved_recipes||0}</b><small>Saved recipes</small></div><p><strong>Emerging cuisines:</strong> ${esc(cuisines.join(", ")||"Not enough feedback yet")}</p><p><strong>Often-liked ingredients:</strong> ${esc(likes.join(", ")||"Not enough feedback yet")}</p><small>${esc(taste.note||"")}</small>`;
 $("recommendGrid").innerHTML=(recs.recommendations||[]).map(x=>`<article class="saved-card"><small class="eyebrow">FROM YOUR COOKBOOK · MATCH ${x.score}</small><h3>${esc(x.title)}</h3><p>${esc(x.cuisine)} · ${esc(x.description)}</p><small class="recommend-why">Why this fits: ${esc((x.why||[]).join(", "))}</small><button class="outline" data-recommend-open="${x.id}">Open recipe</button></article>`).join("")||'<div class="empty">Save a few recipes and share feedback to unlock personalised suggestions.</div>';
 }catch(e){}
}
$("saveProfile").onclick=async()=>{
 const body={diet:$("profileDiet").value,cuisines:[...$("cuisineChecks").querySelectorAll("input:checked")].map(x=>x.value),favourite_ingredients:$("favouriteIngredients").value.split(",").map(x=>x.trim()).filter(Boolean),disliked_ingredients:$("dislikedIngredients").value.split(",").map(x=>x.trim()).filter(Boolean)};
 try{await api("/api/profile/preferences",{method:"PUT",body:JSON.stringify(body)});toast("Your kitchen profile is saved.");await loadProfileView()}catch(e){toast(e.message)}
};
$("recommendGrid").onclick=async e=>{const b=e.target.closest("[data-recommend-open]");if(!b)return;try{let rows=await api("/api/recipes/saved"),r=rows.find(x=>x.id===+b.dataset.recommendOpen);if(r){resetGenerationWorkspace();view("generate");recipe=r.recipe;renderRecipe(recipe);$("result").classList.remove("hidden");$("result").scrollIntoView({behavior:"smooth"})}}catch(err){toast(err.message)}};

// Mise 5.0 — Smart Pantry & Meal Planning
async function loadPantryWorkspace(){
 try{await Promise.all([loadPantry(),loadShoppingList(),loadMealPlan()])}catch(e){toast(e.message)}
}
async function loadPantry(){
 const d=await api("/api/pantry"), rows=d.items||[];
 $("pantryCount").textContent=d.count||0;$("lowStockCount").textContent=d.low_stock_count||0;
 $("expiringCount").textContent=d.expiring_count||0;$("expiredCount").textContent=d.expired_count||0;
 $("pantryGrid").innerHTML=rows.map(x=>{
  let status=x.days_to_expiry<0?`Expired ${Math.abs(x.days_to_expiry)}d ago`:x.days_to_expiry===0?"Expires today":x.days_to_expiry!=null&&x.days_to_expiry<=5?`Use within ${x.days_to_expiry}d`:x.low_stock?"Running low":"In stock";
  let cls=x.days_to_expiry<0?"expired":x.days_to_expiry!=null&&x.days_to_expiry<=5?"expiring":x.low_stock?"low":"";
  return `<article class="pantry-item ${cls}"><div><small>${esc(x.category)} · ${esc(x.storage)}</small><h3>${esc(x.name)}</h3><b>${esc(x.quantity)} ${esc(x.unit)}</b><span class="pantry-status">${esc(status)}</span>${x.expiry_date?`<small>Best before ${esc(x.expiry_date)}</small>`:""}</div><div class="pantry-item-actions"><button class="outline" data-use="${x.id}">Use 1</button><button class="outline" data-remove-pantry="${x.id}">Remove</button></div></article>`
 }).join("")||'<div class="empty">Your pantry is empty. Add a few ingredients to get started.</div>';
 const exp=rows.filter(x=>x.days_to_expiry!==null&&x.days_to_expiry>=0&&x.days_to_expiry<=5).sort((a,b)=>a.days_to_expiry-b.days_to_expiry);
 $("expiryNudge").innerHTML=exp.length?`<b>Use these soon</b><p>${exp.map(x=>`${esc(x.name)} (${x.days_to_expiry===0?"today":x.days_to_expiry+" days"})`).join(" · ")}</p>`:"<b>Your pantry looks calm.</b><p>Items approaching their expiry date will appear here.</p>";
}
$("pantryForm").onsubmit=async e=>{
 e.preventDefault();
 const body={name:$("pantryName").value,quantity:+$("pantryQuantity").value,unit:$("pantryUnit").value,category:$("pantryCategory").value,storage:$("pantryStorage").value,purchase_date:$("pantryPurchase").value||null,expiry_date:$("pantryExpiry").value||null,low_stock_threshold:+$("pantryThreshold").value};
 try{await api("/api/pantry",{method:"POST",body:JSON.stringify(body)});$("pantryForm").reset();$("pantryQuantity").value=1;$("pantryThreshold").value=1;await loadPantry();toast("Added to your pantry.")}catch(err){toast(err.message)}
};
$("pantryGrid").onclick=async e=>{
 const use=e.target.closest("[data-use]"),del=e.target.closest("[data-remove-pantry]");
 try{if(use)await api(`/api/pantry/use/${use.dataset.use}?quantity=1`,{method:"POST"});if(del){if(!confirm("Remove this ingredient from your pantry?"))return;await api(`/api/pantry/${del.dataset.removePantry}`,{method:"DELETE"});}await loadPantry()}catch(err){toast(err.message)}
};
$("refreshPantry").onclick=loadPantry;
$("cookFromPantry").onclick=async()=>{
 try{const d=await api("/api/pantry/suggestions");if(!d.ingredients.length){toast("Add ingredients to your pantry first.");return}
 items=d.ingredients.slice(0,30);renderChips();view("generate");
 const expiring=(d.prioritise||[]).map(x=>x.name);if(expiring.length)toast("Prioritising ingredients nearing expiry: "+expiring.join(", "));
 $("generateView").scrollIntoView({behavior:"smooth"});generateOptions();
 }catch(e){toast(e.message)}
};
async function loadShoppingList(){
 const [rows,summary]=await Promise.all([api("/api/shopping-list"),api("/api/shopping-list/summary")]);
 $("shoppingSummary").innerHTML=`<div><b>${summary.pending_count}</b><small>To buy</small></div><div><b>${summary.purchased_count}</b><small>Purchased</small></div><div><b>₹${Number(summary.estimated_pending_total||0).toFixed(0)}</b><small>Estimated pending</small></div><div><b>₹${Number(summary.actual_spend||0).toFixed(0)}</b><small>Recorded spend</small></div><p>${summary.unpriced_count} pending item(s) have no estimated price. Prices are user-entered estimates, not live market rates.</p>`;
 $("shoppingList").innerHTML=rows.map(x=>`<div class="shopping-row ${x.purchased?"purchased":""}"><label><input type="checkbox" data-shop-check="${x.id}" ${x.purchased?"checked":""}><span>${esc(x.name)}</span></label><small>${esc(x.quantity)} · ${esc(x.category)}</small><div class="shopping-cost-fields"><input type="number" min="0" step="0.01" placeholder="Est ₹" value="${x.estimated_cost??""}" data-estimate="${x.id}"><input type="number" min="0" step="0.01" placeholder="Paid ₹" value="${x.actual_cost??""}" data-actual="${x.id}"><button type="button" class="outline" data-save-cost="${x.id}">Save</button></div><button data-shop-delete="${x.id}">×</button></div>`).join("")||'<p class="empty">Your shopping list is empty.</p>';
}
$("shoppingForm").onsubmit=async e=>{
 e.preventDefault();try{await api("/api/shopping-list",{method:"POST",body:JSON.stringify({name:$("shoppingName").value,quantity:$("shoppingQty").value,category:"Other",estimated_cost:$("shoppingEstimate").value===""?null:Number($("shoppingEstimate").value)})});$("shoppingName").value="";$("shoppingQty").value="";$("shoppingEstimate").value="";await loadShoppingList()}catch(err){toast(err.message)}
};
$("shoppingList").onclick=async e=>{
 const c=e.target.closest("[data-shop-check]"),d=e.target.closest("[data-shop-delete]"),save=e.target.closest("[data-save-cost]");
 try{if(c)await api(`/api/shopping-list/${c.dataset.shopCheck}`,{method:"PATCH",body:JSON.stringify({purchased:c.checked})});if(d){if(!confirm("Remove this item from your shopping list?"))return;await api(`/api/shopping-list/${d.dataset.shopDelete}`,{method:"DELETE"});}if(save){const id=save.dataset.saveCost;const estimated=document.querySelector(`[data-estimate="${id}"]`).value;const actual=document.querySelector(`[data-actual="${id}"]`).value;await api(`/api/shopping-list/${id}/cost`,{method:"PUT",body:JSON.stringify({estimated_cost:estimated===""?null:Number(estimated),actual_cost:actual===""?null:Number(actual)})});toast("Shopping costs saved.")}await loadShoppingList()}catch(err){toast(err.message)}
};
// Mise 7.6 — Intelligent weekly meal planner
let plannerWeekOffset=0;
function plannerWeekRange(offset=plannerWeekOffset){
 const now=new Date(),start=new Date(now);start.setHours(0,0,0,0);start.setDate(start.getDate()-start.getDay()+offset*7);
 const end=new Date(start);end.setDate(start.getDate()+6);
 const iso=d=>`${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,"0")}-${String(d.getDate()).padStart(2,"0")}`;
 return {start,end,startISO:iso(start),endISO:iso(end)};
}
async function loadMealPlan(){
 const range=plannerWeekRange();
 const [summary]=await Promise.all([api(`/api/meal-plan/insights?start=${range.startISO}&end=${range.endISO}`)]);
 const rows=summary.entries||[];
 const fmt=d=>d.toLocaleDateString(undefined,{weekday:"short",month:"short",day:"numeric"});
 $("weekLabel").textContent=plannerWeekOffset===0?"This week":`${fmt(range.start)} – ${fmt(range.end)}`;
 const slots=["Breakfast","Lunch","Dinner","Snack"];
 const dayCards=[];
 for(let i=0;i<7;i++){
  const day=new Date(range.start);day.setDate(day.getDate()+i);const date=rangeDate(day);
  const dayRows=rows.filter(x=>x.date===date);
  dayCards.push(`<article class="planner-day ${date===localDateValue()?"is-today":""}"><div class="planner-day-head"><b>${fmt(day)}</b>${date===localDateValue()?'<span>Today</span>':""}</div>${slots.map(slot=>{const found=dayRows.filter(x=>x.meal_type===slot);return `<div class="planner-slot"><small>${slot}</small>${found.map(x=>`<div class="planner-meal"><b>${esc(x.title)}</b><button type="button" data-meal-delete="${x.id}" aria-label="Remove ${esc(x.title)}">×</button><button type="button" data-meal-open="${x.id}">Open</button></div>`).join("")||`<button class="planner-add-slot" type="button" data-slot-date="${date}" data-slot-type="${slot}">+ Add</button>`}</div>`}).join("")}</article>`);
 }
 $("mealPlanList").innerHTML=`<div class="planner-week-grid">${dayCards.join("")}</div>`;
 const cost=summary.cost_estimate||{};
 $("mealPlanInsights").innerHTML=`<div class="planner-stat"><b>${summary.meal_count||0}</b><small>Meals planned</small></div><div class="planner-stat"><b>${summary.unique_ingredients||0}</b><small>Unique ingredients</small></div><div class="planner-stat"><b>${summary.pantry_coverage_percent||0}%</b><small>Pantry coverage</small></div><div class="planner-stat"><b>${cost.amount_inr!=null?`₹${Math.round(cost.amount_inr)}`:"—"}</b><small>Indicative ingredient cost</small></div><div class="planner-missing"><b>${summary.missing_count||0} ingredients to source · ${summary.reused_ingredient_count||0} ingredients reused across meals</b><small>${esc(cost.coverage_note||"")}${cost.amount_inr!=null?` Indicative subtotal: ₹${Math.round(cost.amount_inr)}.`:""}</small>${(summary.reused_ingredients||[]).length?`<small>Shared ingredients: ${summary.reused_ingredients.map(x=>`${esc(x.name)} (${x.meal_count} meals)`).join(" · ")}</small>`:""}</div>`;
 $("mealPlanInsights").dataset.summary=JSON.stringify(summary);
}
function rangeDate(d){return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,"0")}-${String(d.getDate()).padStart(2,"0")}`}
$("mealPlanList").onclick=async e=>{
 const del=e.target.closest("[data-meal-delete]"),open=e.target.closest("[data-meal-open]"),slot=e.target.closest("[data-slot-date]");
 try{
  if(del){if(!confirm("Remove this meal from your plan?"))return;await api(`/api/meal-plan/${del.dataset.mealDelete}`,{method:"DELETE"});await loadMealPlan();return}
  if(open){const rows=await api(`/api/meal-plan?start=${plannerWeekRange().startISO}&end=${plannerWeekRange().endISO}`);const item=rows.find(x=>x.id===+open.dataset.mealOpen);if(item){recipe=item.recipe;renderRecipe(recipe);view("generate");$("result").classList.remove("hidden");$("result").scrollIntoView({behavior:"smooth"})}return}
  if(slot){if(recipe){openMealPlanModal(recipe,slot.dataset.slotDate,slot.dataset.slotType)}else toast("Open or generate a recipe first, or choose a suggestion below.")}
 }catch(err){toast(err.message)}
};
$("weekPrev").onclick=async()=>{plannerWeekOffset--;try{await loadMealPlan()}catch(e){toast(e.message)}};
$("weekNext").onclick=async()=>{plannerWeekOffset++;try{await loadMealPlan()}catch(e){toast(e.message)}};
$("mealSuggestionsBtn").onclick=async()=>{
 const box=$("mealSuggestions");box.classList.remove("hidden");box.innerHTML='<p class="muted">Finding ideas from your Cookbook and pantry…</p>';
 try{const d=await api("/api/meal-plan/suggestions");const rows=d.suggestions||[];box.innerHTML=`<div class="suggestions-head"><div><b>Picked for your kitchen</b><small>Ranked using your saved recipes, feedback, preferences and pantry overlap.</small></div><button class="outline" id="hideMealSuggestions" type="button">Hide</button></div><div class="suggestion-grid">${rows.map((x,i)=>`<article class="suggestion-card"><small>${esc(x.cuisine||"YOUR COOKBOOK")} · ${x.pantry_match_count} pantry matches</small><h3>${esc(x.title)}</h3><p>${esc(x.reason)}</p><small>${esc((x.pantry_matches||[]).slice(0,4).join(", ")||"Saved recipe")}</small><button type="button" class="outline" data-suggest-index="${i}">Add to week</button></article>`).join("")||'<p class="empty">Save recipes and add pantry ingredients to receive personalised suggestions.</p>'}</div>`;box.dataset.rows=JSON.stringify(rows)}catch(e){box.innerHTML=`<p class="empty">${esc(e.message)}</p>`}
};
$("mealSuggestions").onclick=e=>{
 if(e.target.closest("#hideMealSuggestions")){$("mealSuggestions").classList.add("hidden");return}
 const b=e.target.closest("[data-suggest-index]");if(!b)return;
 try{const rows=JSON.parse($("mealSuggestions").dataset.rows||"[]"),item=rows[+b.dataset.suggestIndex];if(item){const firstDay=plannerWeekRange().startISO;openMealPlanModal(item.recipe,firstDay<localDateValue()?localDateValue():firstDay,"Dinner")}}catch(err){toast("Couldn't open that suggestion.")}
};
$("weekShoppingBtn").onclick=async()=>{
 const r=plannerWeekRange();try{const d=await api(`/api/meal-plan/shopping-list?start=${r.startISO}&end=${r.endISO}`,{method:"POST"});toast(d.message);await loadShoppingList()}catch(e){toast(e.message)}
};

// Mise 7.1.4 — custom Meal Planner dialog (keeps the existing API contract)
let mealPlanRecipe=null;
function localDateValue(date=new Date()){
 return `${date.getFullYear()}-${String(date.getMonth()+1).padStart(2,"0")}-${String(date.getDate()).padStart(2,"0")}`;
}
function openMealPlanModal(selectedRecipe,selectedDate=null,selectedType="Dinner"){
 if(!selectedRecipe)return;
 mealPlanRecipe=selectedRecipe;
 const modal=$("mealPlanModal"),dateInput=$("mealPlanDate");
 dateInput.value=selectedDate||localDateValue();
 dateInput.min=localDateValue();
 $("mealPlanType").value=selectedType||"Dinner";
 $("mealPlanError").textContent="";
 const submit=$("mealPlanSubmit");submit.disabled=false;submit.innerHTML='Add to my week <b>↗</b>';
 modal.classList.remove("hidden");
 document.body.classList.add("modal-open");
 window.setTimeout(()=>dateInput.focus(),80);
}
function closeMealPlanModal(){
 const modal=$("mealPlanModal");
 if(!modal)return;
 modal.classList.add("hidden");
 document.body.classList.remove("modal-open");
 mealPlanRecipe=null;
 const trigger=$("planRecipe");if(trigger)trigger.focus();
}
$("recipeCard").addEventListener("click",async e=>{
 if(e.target.closest("#addMissingShopping")&&recipe){try{const d=await api(recipe.cost_estimate?"/api/budget/shopping-list":"/api/shopping-list/from-recipe",{method:"POST",body:JSON.stringify({recipe})});toast(d.message||`Added ${d.count||0} missing ingredients. Estimated additional cost: ₹${Number(d.estimated_additional_cost||0).toFixed(2)}`);view("pantry")}catch(err){toast(err.message)}}
 if(e.target.closest("#planRecipe")&&recipe)openMealPlanModal(recipe);
});
$("mealPlanCancel").addEventListener("click",closeMealPlanModal);
$("mealPlanClose").addEventListener("click",closeMealPlanModal);
$("mealPlanModal").addEventListener("click",e=>{if(e.target===$("mealPlanModal"))closeMealPlanModal()});
document.addEventListener("keydown",e=>{if(e.key==="Escape"&&!$("mealPlanModal").classList.contains("hidden"))closeMealPlanModal()});
$("mealPlanForm").addEventListener("submit",async e=>{
 e.preventDefault();
 if(!mealPlanRecipe)return;
 const date=$("mealPlanDate").value,meal=$("mealPlanType").value;
 const parsed=new Date(`${date}T00:00:00`);
 if(!date||Number.isNaN(parsed.getTime())||localDateValue(parsed)!==date){$("mealPlanError").textContent="Please choose a valid cooking date.";return;}
 if(date<localDateValue()){$("mealPlanError").textContent="Please choose today or a future date.";return;}
 const submit=$("mealPlanSubmit");submit.disabled=true;submit.textContent="Adding to your week…";
 $("mealPlanError").textContent="";
 try{
  await api("/api/meal-plan",{method:"POST",body:JSON.stringify({plan_date:date,meal_type:meal,recipe:mealPlanRecipe})});
  closeMealPlanModal();toast("Added to your weekly meal plan.");
  try{await loadMealPlan();view("pantry")}catch(refreshError){toast("Meal saved, but the planner could not refresh: "+refreshError.message)}
 }catch(err){$("mealPlanError").textContent=err.message||"Couldn't add this meal. Please try again.";submit.disabled=false;submit.innerHTML='Add to my week <b>↗</b>';}
});

boot();


/* Mise 2.0 — interactive AI Chef */
let cookingSession=null, chefStep=0, chefCompleted=new Set(), timerHandle=null, timerRemaining=0;
function stopTimer(){if(timerHandle){clearInterval(timerHandle);timerHandle=null}}
function fmtTime(n){let m=Math.floor(n/60),s=n%60;return String(m).padStart(2,"0")+":"+String(s).padStart(2,"0")}
function showChefTimer(){ $("timerDisplay").textContent=fmtTime(timerRemaining); }
function renderChefStep(){
  if(!cookingSession)return;
  const steps=cookingSession.recipe.instructions||[], total=steps.length;
  chefStep=Math.max(0,Math.min(chefStep,total-1));
  $("chefStepLabel").textContent=`STEP ${chefStep+1} OF ${total}`;
  $("chefStepNumber").textContent=String(chefStep+1).padStart(2,"0");
  $("chefStepText").textContent=steps[chefStep]||"Cooking complete.";
  $("chefStepHint").textContent=chefCompleted.has(chefStep)?"This step is marked complete. You can revisit it anytime.":"Take your time. Ask your AI Chef if you need help.";
  $("chefPercent").textContent=Math.round((chefCompleted.size/Math.max(total,1))*100)+"%";
  $("chefProgressBar").style.width=(chefCompleted.size/Math.max(total,1)*100)+"%";
  $("chefPrevious").disabled=chefStep===0;
  $("chefNext").textContent=chefStep===total-1?"Finish cooking ✓":"Next step →";
  $("chefNext").disabled=false;
  $("timerMinutes").value=3;timerRemaining=180;stopTimer();showChefTimer();$("timerStatus").textContent="Set a timer for this step";
  $("chefMessages").innerHTML='<div class="chef-bubble assistant">I’m here to help. Ask me anything about the current step.</div>';
}
async function persistChef(status="active"){
  if(!cookingSession)return;
  try{
    cookingSession=await api(`/api/cooking-sessions/${cookingSession.id}`,{method:"PATCH",body:JSON.stringify({current_step:chefStep,completed_steps:[...chefCompleted],status})});
  }catch(e){toast(e.message)}
}
async function startCooking(){
  if(!recipe||!Array.isArray(recipe.instructions)||!recipe.instructions.length){toast("This recipe has no cooking steps.");return}
  try{
    if(pendingCooking && pendingCooking.recipe?.title===recipe.title){
      cookingSession=pendingCooking;pendingCooking=null;if($("resumeCooking"))$("resumeCooking").classList.add("hidden");
    }else{
      cookingSession=await api("/api/cooking-sessions",{method:"POST",body:JSON.stringify({recipe})});
    }
    chefStep=cookingSession.current_step||0;chefCompleted=new Set(cookingSession.completed_steps||[]);
    renderChefStep();$("chefModal").classList.remove("hidden");document.body.classList.add("chef-open");
  }catch(e){toast(e.message)}
}
function closeChef(){stopTimer();$("chefModal").classList.add("hidden");document.body.classList.remove("chef-open");if(cookingSession){persistChef("paused").then(loadLatestCooking)}}
$("closeChef").onclick=closeChef;
$("chefPrevious").onclick=async()=>{if(chefStep>0){chefStep--;await persistChef();renderChefStep()}};
$("chefNext").onclick=async()=>{
  const total=cookingSession?.recipe?.instructions?.length||0;
  chefCompleted.add(chefStep);
  if(chefStep>=total-1){
    await persistChef("completed");stopTimer();
    $("chefStepText").textContent="You've finished cooking. Enjoy your meal!";
    $("chefStepHint").textContent="Your cooking session has been marked complete.";
    $("chefNext").textContent="Completed ✓";$("chefNext").disabled=true;
    $("chefPercent").textContent="100%";$("chefProgressBar").style.width="100%";
    toast("Cooking session completed. Bon appétit!");
  }else{chefStep++;await persistChef();renderChefStep()}
};
$("startTimer").onclick=()=>{
  stopTimer();let mins=Math.max(1,Math.min(180,Number($("timerMinutes").value)||3));
  timerRemaining=mins*60;showChefTimer();$("timerStatus").textContent="Timer running";
  timerHandle=setInterval(()=>{timerRemaining--;showChefTimer();if(timerRemaining<=0){stopTimer();$("timerStatus").textContent="Time is up!";toast("Your cooking timer has finished.")}},1000);
};
$("resetTimer").onclick=()=>{stopTimer();timerRemaining=Math.max(1,Math.min(180,Number($("timerMinutes").value)||3))*60;showChefTimer();$("timerStatus").textContent="Timer reset"};
$("chefChatForm").onsubmit=async e=>{
  e.preventDefault();let q=$("chefQuestion").value.trim();if(!q||!cookingSession)return;
  let user=document.createElement("div");user.className="chef-bubble user";user.textContent=q;$("chefMessages").appendChild(user);
  $("chefQuestion").value="";$("chefSend").disabled=true;$("chefSend").textContent="…";
  let wait=document.createElement("div");wait.className="chef-bubble assistant";wait.textContent="Thinking…";$("chefMessages").appendChild(wait);$("chefMessages").scrollTop=$("chefMessages").scrollHeight;
  try{let d=await api(`/api/cooking-sessions/${cookingSession.id}/chat`,{method:"POST",body:JSON.stringify({message:q})});wait.innerHTML=renderMarkdown(d.answer)}
  catch(err){wait.textContent=err.message}
  finally{$("chefSend").disabled=false;$("chefSend").textContent="Ask";$("chefMessages").scrollTop=$("chefMessages").scrollHeight}
};

async function loadLatestCooking(){
  try{
    pendingCooking=await api("/api/cooking-sessions/latest");
    if($("resumeCooking"))$("resumeCooking").classList.toggle("hidden",!pendingCooking);
  }catch(e){pendingCooking=null;if($("resumeCooking"))$("resumeCooking").classList.add("hidden")}
}
if($("resumeCooking"))$("resumeCooking").onclick=()=>{
  if(!pendingCooking)return;
  cookingSession=pendingCooking;
  recipe=pendingCooking.recipe;
  chefStep=pendingCooking.current_step||0;
  chefCompleted=new Set(pendingCooking.completed_steps||[]);
  renderChefStep();$("chefModal").classList.remove("hidden");document.body.classList.add("chef-open");
};


// Mise 8.0 — nutrition insights dashboard
let nutritionWeekOffset=0;
function nutritionDates(){
 const today=new Date();today.setDate(today.getDate()+nutritionWeekOffset*7);
 const end=new Date(today);const start=new Date(today);start.setDate(start.getDate()-6);
 const iso=d=>`${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,"0")}-${String(d.getDate()).padStart(2,"0")}`;
 return {start:iso(start),end:iso(end),label:`${start.toLocaleDateString(undefined,{month:"short",day:"numeric"})} – ${end.toLocaleDateString(undefined,{month:"short",day:"numeric"})}`};
}
const nutritionFmt=(v,unit="")=>v==null?"—":`${Number(v).toLocaleString(undefined,{maximumFractionDigits:1})}${unit}`;
function renderNutritionBars(rows){
 const max=Math.max(1,...rows.map(x=>Number(x.actual.calories_kcal)||0));
 $("nutritionCaloriesChart").innerHTML=rows.map(x=>`<div class="nutrition-bar-col"><b>${x.actual.calories_kcal==null?"—":Math.round(x.actual.calories_kcal)}</b><span class="nutrition-bar"><i style="height:${x.actual.calories_kcal==null?0:Math.max(3,(x.actual.calories_kcal/max)*100)}%"></i></span><small>${new Date(x.date+"T12:00:00").toLocaleDateString(undefined,{weekday:"short"})}</small></div>`).join("");
 const totals=rows.reduce((a,x)=>{a.protein+=Number(x.actual.protein_g)||0;a.fibre+=Number(x.actual.fibre_g)||0;return a},{protein:0,fibre:0});
 $("nutritionMacroChart").innerHTML=`<div class="nutrition-macro"><b>${nutritionFmt(totals.protein," g")}</b><small>Protein recorded</small></div><div class="nutrition-macro"><b>${nutritionFmt(totals.fibre," g")}</b><small>Fibre recorded</small></div>`;
}
async function loadNutritionDashboard(){
 const range=nutritionDates();$("nutritionRangeLabel").textContent=range.label;
 try{
  const [data,targets]=await Promise.all([api(`/api/nutrition/insights?start=${range.start}&end=${range.end}`),api("/api/nutrition/targets")]);
  $("targetCalories").value=targets.calories_kcal??"";$("targetProtein").value=targets.protein_g??"";$("targetFibre").value=targets.fibre_g??"";
  const a=data.actual.totals||{},t=data.targets||{};
  const metrics=[["Calories",a.calories_kcal,"kcal","calories_kcal"],["Protein",a.protein_g,"g","protein_g"],["Carbohydrates",a.carbs_g,"g",null],["Fat",a.fat_g,"g",null],["Fibre",a.fibre_g,"g","fibre_g"],["Sodium",a.sodium_mg,"mg",null]];
  $("nutritionToday").innerHTML=`<div class="nutrition-kpis"><div><b>${data.actual.meals}</b><small>Completed cookings</small></div><div><b>${data.planned.meals}</b><small>Meals planned</small></div><div><b>${nutritionFmt(a.calories_kcal," kcal")}</b><small>Recorded calories · period</small></div><div><b>${nutritionFmt(a.protein_g," g")}</b><small>Recorded protein · period</small></div></div><div class="nutrition-metric-grid">${metrics.map(([name,val,unit,key])=>`<div><b>${nutritionFmt(val,unit)}</b><small>${name}</small>${key&&t[key]?`<span>${Math.round((Number(val)||0)/(Number(t[key])*7)*100)}% of 7-day target</span>`:""}</div>`).join("")}</div>`;
  renderNutritionBars(data.daily||[]);
  $("nutritionDailyBreakdown").innerHTML=`<div class="nutrition-daily-table"><div class="nutrition-daily-head"><b>Day</b><b>Meals</b><b>Calories</b><b>Protein</b><b>Fibre</b></div>${(data.daily||[]).map(day=>`<div class="nutrition-daily-row"><span>${new Date(day.date+"T12:00:00").toLocaleDateString(undefined,{weekday:"short",month:"short",day:"numeric"})}</span><span>${day.actual_meals}</span><span>${nutritionFmt(day.actual.calories_kcal," kcal")}</span><span>${nutritionFmt(day.actual.protein_g," g")}</span><span>${nutritionFmt(day.actual.fibre_g," g")}</span></div>`).join("")}</div>`;
  const planned=data.planned.totals||{};
  $("nutritionComparison").innerHTML=`<div class="nutrition-compare-row"><b>Planned</b><span>${data.planned.meals} meals</span><span>${nutritionFmt(planned.calories_kcal," kcal")}</span><span>${nutritionFmt(planned.protein_g," g protein")}</span></div><div class="nutrition-compare-row"><b>Completed</b><span>${data.actual.meals} cookings</span><span>${nutritionFmt(a.calories_kcal," kcal")}</span><span>${nutritionFmt(a.protein_g," g protein")}</span></div><small>Totals are summed from each recipe's stored per-serving estimate. They are not a claim about all food actually consumed.</small>`;
  const notes=[...(data.insights||[])];
  if(t.calories_kcal||t.protein_g||t.fibre_g){notes.push("Your targets are shown as reference points. Compare them with your own needs and, where appropriate, professional guidance.");}
  if(!data.actual.meals)notes.push("Once you mark a cooking session as completed, its saved recipe nutrition can appear here.");
  $("nutritionPersonalInsights").innerHTML=notes.map(x=>`<p>${esc(x)}</p>`).join("")||"<p>Keep cooking and completing sessions to build a useful nutrition trend.</p>";
  $("nutritionDataNote").textContent=data.data_note||"Nutrition estimates only.";
 }catch(e){toast("Nutrition insights could not be loaded: "+e.message)}
}
$("saveNutritionTargets").onclick=async()=>{
 const body={calories_kcal:$("targetCalories").value||null,protein_g:$("targetProtein").value||null,fibre_g:$("targetFibre").value||null};
 try{await api("/api/nutrition/targets",{method:"PUT",body:JSON.stringify(body)});toast("Your nutrition targets are saved.");await loadNutritionDashboard()}catch(e){toast(e.message)}
};
$("nutritionPrev").onclick=()=>{nutritionWeekOffset--;loadNutritionDashboard()};
$("nutritionNext").onclick=()=>{if(nutritionWeekOffset<0){nutritionWeekOffset++;loadNutritionDashboard()}};


// Mobile app shell: top app bar, bottom tab bar, "More" sheet, resume bar (phones only; CSS hides them on larger screens)
(function(){
 const mq=window.matchMedia("(max-width: 700px)");
 const sb=$("appSidebar"),bd=$("mBackdrop"),tabs=document.querySelectorAll("#mTabbar button");
 const titles={"MY COOKBOOK":"My Cookbook","MY KITCHEN PROFILE":"Kitchen Profile","SMART PANTRY":"Pantry Inventory","NUTRITION INSIGHTS":"Nutrition Insights","RECIPE STUDIO":"Recipe Studio"};
 function setSheet(open){sb.classList.toggle("mobile-nav-open",open);bd.classList.toggle("show",open&&mq.matches);if(typeof updateSidebarToggle==="function")updateSidebarToggle()}
 function goView(v){const b=document.querySelector('.nav[data-view="'+v+'"]');if(b)b.click()}
 function scrollToEl(sel){requestAnimationFrame(()=>{const el=document.querySelector(sel);if(el)el.scrollIntoView({behavior:"smooth",block:"start"})})}
 function sync(){
  const crumb=$("crumb").textContent.trim();
  $("mTitle").textContent=titles[crumb]||"Recipe Studio";
  const v=!$("savedView").classList.contains("hidden")?"saved":!$("pantryView").classList.contains("hidden")?"pantry":(!$("profileView").classList.contains("hidden")||!$("nutritionView").classList.contains("hidden"))?"more":"create";
  if(v==="create"){const keep=tabs[0].classList.contains("on")||tabs[1].classList.contains("on");tabs.forEach((t,i)=>t.classList.toggle("on",i<2?(keep?t.classList.contains("on"):i===0):false))}
  else tabs.forEach(t=>t.classList.toggle("on",t.dataset.tab===v));
 }
 tabs.forEach(t=>t.addEventListener("click",()=>{
  const k=t.dataset.tab;setSheet(false);
  if(k==="create"){goView("generate");tabs.forEach(x=>x.classList.toggle("on",x===t));scrollToEl(".hero")}
  else if(k==="discover"){goView("generate");tabs.forEach(x=>x.classList.toggle("on",x===t));scrollToEl(".discover-section")}
  else if(k==="saved"||k==="pantry"){goView(k);window.scrollTo({top:0})}
  else{setSheet(!sb.classList.contains("mobile-nav-open"))}
 }));
 bd.addEventListener("click",()=>setSheet(false));
 $("mAvatar").addEventListener("click",()=>{setSheet(false);$("openSettings").click()});
 $("mSearch").addEventListener("click",()=>{goView("generate");scrollToEl(".discover-section");setTimeout(()=>{const i=$("catalogueSearch");if(i)i.focus({preventScroll:true})},350)});
 $("mResume").addEventListener("click",()=>$("resumeCooking").click());
 new MutationObserver(sync).observe($("crumb"),{childList:true,characterData:true,subtree:true});
 const rc=$("resumeCooking");
 function syncResume(){$("mResume").classList.toggle("hidden",rc.classList.contains("hidden"))}
 new MutationObserver(syncResume).observe(rc,{attributes:true,attributeFilter:["class"]});syncResume();
 const av=$("avatar");new MutationObserver(()=>{$("mAvatar").textContent=av.textContent||"M"}).observe(av,{childList:true,characterData:true,subtree:true});
 mq.addEventListener&&mq.addEventListener("change",()=>setSheet(false));
 sync();
})();
