/* Observatório dos Trinta-réis — frontend sem dados fictícios. */
const DATA_URL = "../data/processed/occurrences.json";
const META_URL = "../data/processed/metadata.json";
const MONTHS = ["Jan","Fev","Mar","Abr","Mai","Jun","Jul","Ago","Set","Out","Nov","Dez"];
let records = [], map, layer, yearChart, monthChart;

const el = id => document.getElementById(id);
const fmt = n => new Intl.NumberFormat("pt-BR").format(n ?? 0);
const value = (r, keys) => { for (const k of keys) if (r[k] !== undefined && r[k] !== null && r[k] !== "") return r[k]; return null; };

function initMap(){
  map = L.map("map").setView([-24.35,-46.65],7);
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png",{maxZoom:18,attribution:'&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'}).addTo(map);
  layer = L.markerClusterGroup ? L.markerClusterGroup() : L.layerGroup();
  layer.addTo(map);
}
function yearOf(r){const d=value(r,["eventDate","date"]);if(!d)return null;const y=Number(String(d).slice(0,4));return Number.isFinite(y)?y:null;}
function monthOf(r){const d=value(r,["eventDate","date"]);if(!d)return null;const m=Number(String(d).slice(5,7));return m>=1&&m<=12?m:null;}
function speciesOf(r){return value(r,["species","scientificName"])||"Não informado";}
function filtered(){
  const sp=el("speciesFilter").value, ys=Number(el("yearStart").value)||null, ye=Number(el("yearEnd").value)||null, mo=Number(el("monthFilter").value)||null;
  return records.filter(r=>{const y=yearOf(r),m=monthOf(r);return (!sp||speciesOf(r)===sp)&&(!ys||!y||y>=ys)&&(!ye||!y||y<=ye)&&(!mo||m===mo);});
}
function chart(canvas,labels,data,type="bar"){
  return new Chart(canvas,{type,data:{labels,datasets:[{label:"Registros",data,borderWidth:2,tension:.25,backgroundColor:"rgba(23,107,103,.55)",borderColor:"#176b67"}]},options:{responsive:true,plugins:{legend:{display:false}},scales:{y:{beginAtZero:true,ticks:{precision:0}}}}});
}
function render(){
  const rows=filtered();
  const species=[...new Set(rows.map(speciesOf))];
  const individuals=rows.reduce((s,r)=>s+(Number(value(r,["individualCount"]))||0),0);
  const municipalities=new Set(rows.map(r=>value(r,["municipality"])).filter(Boolean));
  el("kpiRecords").textContent=fmt(rows.length);el("kpiSpecies").textContent=fmt(species.length);
  el("kpiIndividuals").textContent=fmt(individuals);el("kpiMunicipalities").textContent=municipalities.size?fmt(municipalities.size):"—";
  const years={};rows.forEach(r=>{const y=yearOf(r);if(y)years[y]=(years[y]||0)+1;});
  const months=Array(12).fill(0);rows.forEach(r=>{const m=monthOf(r);if(m)months[m-1]++;});
  if(yearChart)yearChart.destroy();if(monthChart)monthChart.destroy();
  yearChart=chart(el("yearChart"),Object.keys(years).sort(),Object.keys(years).sort().map(y=>years[y]));
  monthChart=chart(el("monthChart"),MONTHS,months);
  const bySp={};rows.forEach(r=>bySp[speciesOf(r)]=(bySp[speciesOf(r)]||0)+1);
  el("speciesSummary").innerHTML=Object.entries(bySp).sort((a,b)=>b[1]-a[1]).map(([name,n])=>'<div class="species-card"><strong>'+fmt(n)+'</strong><span><i>'+name+'</i></span></div>').join("")||"Sem registros para os filtros selecionados.";
  layer.clearLayers();let mapped=0;
  rows.forEach(r=>{if(r.coordinateQuality && r.coordinateQuality!=="accepted")return;const lat=Number(value(r,["decimalLatitude"])),lon=Number(value(r,["decimalLongitude"]));if(!Number.isFinite(lat)||!Number.isFinite(lon)||Math.abs(lat)>90||Math.abs(lon)>180)return;
    const date=value(r,["eventDate","date"])||"Data não informada";
    const marker=L.circleMarker([lat,lon],{radius:5,weight:1,color:"#174f50",fillColor:"#d89a43",fillOpacity:.8});
    marker.bindPopup('<strong>'+speciesOf(r)+'</strong><br>'+date+'<br>GBIF ID: '+(value(r,["gbifID"])||"não informado"));layer.addLayer(marker);mapped++;
  });
  el("mapStatus").textContent=fmt(mapped)+" registros mapeados · "+fmt(rows.length-mapped)+" sem coordenada validada";
}
async function load(){
  initMap();
  try{
    const response=await fetch(DATA_URL);if(!response.ok)throw new Error("Arquivo de ocorrências ainda não publicado.");
    const data=await response.json();records=Array.isArray(data)?data:(data.records||[]);
    const names=[...new Set(records.map(speciesOf))].sort();
    names.forEach(n=>el("speciesFilter").add(new Option(n,n)));
    const years=[...new Set(records.map(yearOf).filter(Boolean))].sort((a,b)=>a-b);
    years.forEach(y=>{el("yearStart").add(new Option(y,y));el("yearEnd").add(new Option(y,y));});
    ["speciesFilter","yearStart","yearEnd","monthFilter"].forEach(id=>el(id).addEventListener("change",render));
    el("clearFilters").addEventListener("click",()=>{["speciesFilter","yearStart","yearEnd","monthFilter"].forEach(id=>el(id).value="");render();});
    render();el("dataStatus").textContent=fmt(records.length)+" registros no arquivo processado.";
    const meta=await fetch(META_URL);if(meta.ok){const m=await meta.json();const review=m.coordinate_quality?.review_required||0;const missing=m.coordinate_quality?.missing_or_invalid||0;el("metadata").textContent="Última atualização: "+(m.generated_at||"não informada")+" · Registros: "+fmt(m.records||records.length)+" · Download GBIF: "+(m.download_key||"não informado")+" · DOI: "+(m.download_doi||"não informado")+" · Coordenadas em revisão: "+fmt(review+missing);}
  }catch(error){el("mapStatus").textContent="Dados ainda não publicados";el("dataStatus").textContent=error.message+" A interface está pronta, mas não exibe valores demonstrativos.";}
}
document.addEventListener("DOMContentLoaded",load);
