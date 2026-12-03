/* Observatório dos Trinta-réis — filtros integrados e gráficos comparativos. */
const DATA_URL = "../data/processed/occurrences.json";
const META_URL = "../data/processed/metadata.json";
const MONTHS = ["Jan","Fev","Mar","Abr","Mai","Jun","Jul","Ago","Set","Out","Nov","Dez"];
const SPECIES_COLORS = {
  "Thalasseus maximus": "#176b67",
  "Thalasseus acuflavidus": "#d89a43",
  "Sterna hirundinacea": "#5575a5"
};
let records = [], datasetNames = {}, map, layer, yearChart, monthChart, monthSpeciesChart, sourceChart, municipalityChart, decadeChart, mapLegend;

const el = id => document.getElementById(id);
const fmt = n => new Intl.NumberFormat("pt-BR").format(n ?? 0);
const value = (r, keys) => {
  for (const k of keys) if (r[k] !== undefined && r[k] !== null && r[k] !== "") return r[k];
  return null;
};
const escapeHTML = text => String(text ?? "").replace(/[&<>"']/g, c => ({
  "&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"
}[c]));

function addMetric(container, label, number, detail=""){
  const card=document.createElement("div");card.className="quality-card";
  const strong=document.createElement("strong");strong.textContent=fmt(number);
  const title=document.createElement("span");title.textContent=label;
  card.append(strong,title);
  if(detail){const small=document.createElement("small");small.textContent=detail;card.append(small);}
  container.append(card);
}
function renderTransparency(meta){
  const sources=meta.dataset_sources||[];
  const tbody=el("sourceRows");tbody.replaceChildren();
  sources.forEach(source=>{
    const tr=document.createElement("tr");
    const titleCell=document.createElement("td");
    const titleLink=document.createElement("a");
    titleLink.href=source.dataset_url||("https://www.gbif.org/dataset/"+source.dataset_key);
    titleLink.target="_blank";titleLink.rel="noopener";titleLink.textContent=source.title||"Conjunto sem título no catálogo";
    titleCell.append(titleLink);
    const key=document.createElement("small");key.className="dataset-key";key.textContent=source.dataset_key||"";titleCell.append(key);
    if(source.doi){const doi=document.createElement("a");doi.className="dataset-doi";doi.href="https://doi.org/"+source.doi;doi.target="_blank";doi.rel="noopener";doi.textContent="DOI: "+source.doi;titleCell.append(doi);}
    const publisher=document.createElement("td");publisher.textContent=source.publisher||"Não informado";
    const count=document.createElement("td");count.className="numeric";count.textContent=fmt(source.record_count);
    const license=document.createElement("td");license.textContent=source.license_label||"Não informada";
    tr.append(titleCell,publisher,count,license);tbody.append(tr);
  });
  el("sourceStatus").textContent=sources.length
    ? sources.length+" conjuntos de dados identificados · "+fmt(sources.reduce((sum,s)=>sum+(s.record_count||0),0))+" registros contabilizados."
    : "Os metadados dos conjuntos de dados não estão disponíveis nesta extração.";
  const quality=el("qualitySummary");quality.replaceChildren();
  const q=meta.coordinate_quality||{};
  addMetric(quality,"Registros na base",meta.records||0,"Todos os registros aprovados");
  addMetric(quality,"Coordenadas aceitas",q.accepted||0,"Representadas no mapa");
  addMetric(quality,"Coordenadas em revisão",q.review_required||0,"Mantidas na base; não plotadas");
  addMetric(quality,"Sem coordenadas válidas",q.missing_or_invalid||0,"Mantidas na base; não plotadas");
  const details=el("methodologyDetails");details.replaceChildren();
  const date=meta.date_coverage||{};
  const issue=meta.coordinate_issues||{};
  const municipalities=meta.municipalities||{};
  const paragraphs=[
    "Período coberto pelos registros com data válida: "+(date.earliest||"não informado")+" a "+(date.latest||"não informado")+". Registros sem data válida: "+fmt(date.missing_or_invalid||0)+".",
    "Sinalizações espaciais do GBIF: datum geodésico inválido em "+fmt(issue.GEODETIC_DATUM_INVALID||0)+" registros; possível longitude com sinal invertido em "+fmt(issue.SUSPECTED_NEGATED_LONGITUDE||0)+" registros. Um registro pode apresentar mais de uma sinalização.",
    "Há "+fmt(meta.records_with_repeated_event_date_and_coordinates||0)+" registros além da primeira ocorrência em combinações repetidas de data e coordenadas. Essa coincidência não foi usada como critério de exclusão.",
    "Identificação municipal: "+fmt(municipalities.records_with_validated_municipality||0)+" registros validados pelo IBGE; "+fmt(municipalities.municipality_status_counts?.sem_informacao_municipal||0)+" sem informação municipal; "+fmt((municipalities.municipality_status_counts?.conflito_entre_campos||0)+(municipalities.municipality_status_counts?.georreferencia_nao_validada||0)+(municipalities.municipality_status_counts?.nome_nao_validado_IBGE||0))+" pendentes de validação."
  ];
  paragraphs.forEach(text=>{const p=document.createElement("p");p.textContent=text;details.append(p);});
  const basis=meta.basis_of_record||{};
  const basisText=Object.entries(basis).map(([k,v])=>k+": "+fmt(v)).join(" · ");
  if(basisText){const p=document.createElement("p");p.textContent="Natureza dos registros (basisOfRecord): "+basisText+".";details.append(p);}
  const citation=el("downloadCitation");citation.replaceChildren();
  if(meta.download_doi){
    const link=document.createElement("a");link.href="https://doi.org/"+meta.download_doi;link.target="_blank";link.rel="noopener";link.textContent="DOI da extração GBIF: "+meta.download_doi;
    citation.append(link);
    citation.append(document.createTextNode(" · Download "+(meta.download_key||"")+" · Extração em "+(meta.generated_at||"data não informada")+"."));
  }else citation.textContent="DOI da extração GBIF não informado.";
}

function initMap(){
  map = L.map("map").setView([-24.35,-46.65],7);
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png",{maxZoom:18,attribution:'&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'}).addTo(map);
  layer = L.markerClusterGroup ? L.markerClusterGroup() : L.layerGroup();
  layer.addTo(map);
  mapLegend = L.control({position:"bottomright"});
  mapLegend.onAdd = function(){
    const div=L.DomUtil.create("div","species-legend");
    div.innerHTML='<strong>Espécies</strong>'+
      '<span><i style="background:#176b67"></i><em>Thalasseus maximus</em></span>'+
      '<span><i style="background:#d89a43"></i><em>Thalasseus acuflavidus</em></span>'+
      '<span><i style="background:#5575a5"></i><em>Sterna hirundinacea</em></span>';
    L.DomEvent.disableClickPropagation(div);
    return div;
  };
  mapLegend.addTo(map);
}
function yearOf(r){
  const direct=Number(value(r,["year"]));
  if(Number.isFinite(direct)&&direct>0)return direct;
  const d=value(r,["eventDate","date"]);if(!d)return null;
  const y=Number(String(d).slice(0,4));return Number.isFinite(y)?y:null;
}
function monthOf(r){
  const direct=Number(value(r,["month"]));
  if(Number.isInteger(direct)&&direct>=1&&direct<=12)return direct;
  const d=value(r,["eventDate","date"]);if(!d)return null;
  const m=Number(String(d).slice(5,7));return m>=1&&m<=12?m:null;
}
function speciesOf(r){return value(r,["species","scientificName"])||"Não informado";}
function sourceOf(r){
  return value(r,["datasetName"])||datasetNames[value(r,["datasetKey"])]||"Fonte não identificada";
}
function sourceLabel(name){
  const n=String(name||"");
  if(n.includes("eBird"))return "eBird";
  if(n.includes("iNaturalist"))return "iNaturalist";
  if(n.includes("SISBio"))return "ICMBio/SISBio";
  if(n.includes("Observation.org"))return "Observation.org";
  if(n.includes("ZUEC-AVE"))return "ZUEC-AVE";
  if(n.includes("TotalEnergies"))return "TotalEnergies/PMBM";
  if(n.includes("AMNH"))return "AMNH";
  return n;
}
function municipalityOf(r){return value(r,["municipalityName"]);}
function filtered(){
  const sp=el("speciesFilter").value, ys=Number(el("yearStart").value)||null,
    ye=Number(el("yearEnd").value)||null, mo=Number(el("monthFilter").value)||null,
    source=el("sourceFilter").value, municipality=el("municipalityFilter").value;
  return records.filter(r=>{
    const y=yearOf(r),m=monthOf(r);
    return (!sp||speciesOf(r)===sp)&&(!ys||!y||y>=ys)&&(!ye||!y||y<=ye)&&
      (!mo||m===mo)&&(!source||sourceOf(r)===source)&&
      (!municipality||municipalityOf(r)===municipality);
  });
}
function renderMunicipalityTable(rows){
  const tbody=el("municipalityRows");if(!tbody)return;
  tbody.replaceChildren();
  const grouped=new Map();
  rows.forEach(r=>{
    const name=municipalityOf(r);if(!name)return;
    if(!grouped.has(name))grouped.set(name,{count:0,sources:{}});
    const item=grouped.get(name);item.count++;
    const source=value(r,["municipalitySource"])||"Não informado";
    item.sources[source]=(item.sources[source]||0)+1;
  });
  [...grouped.entries()].sort((a,b)=>b[1].count-a[1].count||a[0].localeCompare(b[0],"pt-BR")).forEach(([name,item])=>{
    const tr=document.createElement("tr");
    const city=document.createElement("td");city.textContent=name;
    const count=document.createElement("td");count.className="numeric";count.textContent=fmt(item.count);
    const source=document.createElement("td");
    source.textContent=Object.entries(item.sources).map(([k,v])=>k+": "+fmt(v)).join(" · ");
    tr.append(city,count,source);tbody.append(tr);
  });
  const status=el("municipalityStatus");
  const total=[...grouped.values()].reduce((s,x)=>s+x.count,0);
  if(status)status.textContent=grouped.size
    ? grouped.size+" municípios validados · "+fmt(total)+" registros com identificação municipal."
    : "Não há municípios validados para os filtros selecionados.";
}
function makeChart(canvas,labels,datasets,options={}){
  return new Chart(canvas,{type:options.type||"bar",data:{labels,datasets},
    options:{responsive:true,maintainAspectRatio:true,plugins:{legend:{display:options.legend??false,position:"bottom"}},
      scales:options.scales===false?{}:{
        x:{ticks:{maxRotation:options.xRotation??0,minRotation:0}},
        y:{beginAtZero:true,ticks:{precision:0}}
      },...(options.extra||{})}});
}
function destroyCharts(){
  [yearChart,monthChart,monthSpeciesChart,sourceChart,municipalityChart,decadeChart].forEach(c=>{if(c)c.destroy();});
  yearChart=monthChart=monthSpeciesChart=sourceChart=municipalityChart=decadeChart=null;
}
function renderCharts(rows){
  const years={};rows.forEach(r=>{const y=yearOf(r);if(y)years[y]=(years[y]||0)+1;});
  const yearLabels=Object.keys(years).sort((a,b)=>Number(a)-Number(b));
  const months=Array(12).fill(0);rows.forEach(r=>{const m=monthOf(r);if(m)months[m-1]++;});
  const speciesNames=[...new Set(rows.map(speciesOf))].sort();
  const monthSpecies=speciesNames.map(name=>{
    const data=Array(12).fill(0);
    rows.forEach(r=>{if(speciesOf(r)===name){const m=monthOf(r);if(m)data[m-1]++;}});
    return {label:name,data,borderColor:SPECIES_COLORS[name]||"#657b80",
      backgroundColor:SPECIES_COLORS[name]||"#657b80",tension:.25,fill:false};
  });
  const sourceCounts={};rows.forEach(r=>{const s=sourceOf(r);sourceCounts[s]=(sourceCounts[s]||0)+1;});
  const sourceEntries=Object.entries(sourceCounts).sort((a,b)=>a[1]-b[1]);
  destroyCharts();
  yearChart=makeChart(el("yearChart"),yearLabels,[{label:"Registros",data:yearLabels.map(y=>years[y]),backgroundColor:"rgba(23,107,103,.55)",borderColor:"#176b67",borderWidth:1}]);
  monthChart=makeChart(el("monthChart"),MONTHS,[{label:"Registros",data:months,backgroundColor:"rgba(216,154,67,.65)",borderColor:"#d89a43",borderWidth:1}]);
  monthSpeciesChart=makeChart(el("monthSpeciesChart"),MONTHS,monthSpecies,{type:"line",legend:true,extra:{scales:{x:{},y:{beginAtZero:true,ticks:{precision:0}}}}});
  sourceChart=makeChart(el("sourceChart"),sourceEntries.map(x=>sourceLabel(x[0])),[{label:"Registros",data:sourceEntries.map(x=>x[1]),backgroundColor:"rgba(85,117,165,.65)",borderColor:"#5575a5",borderWidth:1}],{
    legend:false,extra:{indexAxis:"y",scales:{x:{beginAtZero:true,ticks:{precision:0}},y:{ticks:{autoSkip:false}}}}
  });

  const municipalityCounts={};
  rows.forEach(r=>{const name=municipalityOf(r);if(name)municipalityCounts[name]=(municipalityCounts[name]||0)+1;});
  const municipalityEntries=Object.entries(municipalityCounts).sort((a,b)=>b[1]-a[1]).slice(0,15).reverse();
  municipalityChart=makeChart(el("municipalityChart"),municipalityEntries.map(x=>x[0]),[
    {label:"Registros",data:municipalityEntries.map(x=>x[1]),backgroundColor:"rgba(23,107,103,.62)",borderColor:"#176b67",borderWidth:1}
  ],{legend:false,extra:{indexAxis:"y",scales:{x:{beginAtZero:true,ticks:{precision:0}},y:{ticks:{autoSkip:false}}}}});

  const decadeCounts={};
  rows.forEach(r=>{
    const y=yearOf(r);if(!y)return;
    const decade=Math.floor(y/10)*10;
    const key=decade+"–"+(decade+9);
    const sp=speciesOf(r);
    if(!decadeCounts[key])decadeCounts[key]={};
    decadeCounts[key][sp]=(decadeCounts[key][sp]||0)+1;
  });
  const decadeLabels=Object.keys(decadeCounts).sort((a,b)=>Number(a.slice(0,4))-Number(b.slice(0,4)));
  const decadeSpecies=[...new Set(rows.map(speciesOf))].sort();
  decadeChart=makeChart(el("decadeChart"),decadeLabels,decadeSpecies.map(name=>({
    label:name,
    data:decadeLabels.map(label=>decadeCounts[label]?.[name]||0),
    backgroundColor:SPECIES_COLORS[name]||"#657b80",
    borderColor:SPECIES_COLORS[name]||"#657b80",
    borderWidth:1
  })),{legend:true});
}
function render(){
  const rows=filtered();
  const species=[...new Set(rows.map(speciesOf))];
  const individuals=rows.reduce((s,r)=>s+(Number(value(r,["individualCount"]))||0),0);
  const municipalities=new Set(rows.map(municipalityOf).filter(Boolean));
  el("kpiRecords").textContent=fmt(rows.length);el("kpiSpecies").textContent=fmt(species.length);
  el("kpiIndividuals").textContent=fmt(individuals);el("kpiMunicipalities").textContent=fmt(municipalities.size);
  renderMunicipalityTable(rows);
  renderCharts(rows);
  const bySp={};rows.forEach(r=>bySp[speciesOf(r)]=(bySp[speciesOf(r)]||0)+1);
  const summary=el("speciesSummary");summary.replaceChildren();
  Object.entries(bySp).sort((a,b)=>b[1]-a[1]).forEach(([name,n])=>{
    const card=document.createElement("div");card.className="species-card";
    const count=document.createElement("strong");count.textContent=fmt(n);
    const label=document.createElement("span");const italic=document.createElement("i");italic.textContent=name;label.append(italic);
    card.append(count,label);summary.append(card);
  });
  if(!Object.keys(bySp).length)summary.textContent="Sem registros para os filtros selecionados.";
  layer.clearLayers();let mapped=0;
  rows.forEach(r=>{
    if(r.coordinateQuality&&r.coordinateQuality!=="accepted")return;
    const lat=Number(value(r,["decimalLatitude"])),lon=Number(value(r,["decimalLongitude"]));
    if(!Number.isFinite(lat)||!Number.isFinite(lon)||Math.abs(lat)>90||Math.abs(lon)>180)return;
    const date=value(r,["eventDate","date"])||"Data não informada";
    const marker=L.circleMarker([lat,lon],{radius:5,weight:1,color:"#174f50",fillColor:SPECIES_COLORS[speciesOf(r)]||"#d89a43",fillOpacity:.8});
    marker.bindPopup("<strong>"+escapeHTML(speciesOf(r))+"</strong><br>"+escapeHTML(date)+"<br>Município: "+escapeHTML(municipalityOf(r)||"não identificado")+"<br>Fonte: "+escapeHTML(sourceOf(r))+"<br>GBIF ID: "+escapeHTML(value(r,["gbifID"])||"não informado"));
    layer.addLayer(marker);mapped++;
  });
  el("mapStatus").textContent=fmt(mapped)+" registros mapeados · "+fmt(rows.length-mapped)+" sem coordenada validada";
}
function populateFilters(){
  const names=[...new Set(records.map(speciesOf))].sort();
  names.forEach(n=>el("speciesFilter").add(new Option(n,n)));
  const years=[...new Set(records.map(yearOf).filter(Boolean))].sort((a,b)=>a-b);
  years.forEach(y=>{el("yearStart").add(new Option(y,y));el("yearEnd").add(new Option(y,y));});
  [...new Set(records.map(municipalityOf).filter(Boolean))].sort((a,b)=>a.localeCompare(b,"pt-BR"))
    .forEach(n=>el("municipalityFilter").add(new Option(n,n)));
  [...new Set(records.map(sourceOf))].sort((a,b)=>a.localeCompare(b,"pt-BR"))
    .forEach(n=>el("sourceFilter").add(new Option(n,n)));
}
async function load(){
  initMap();
  try{
    const response=await fetch(DATA_URL);
    if(!response.ok)throw new Error("Arquivo de ocorrências ainda não publicado.");
    const data=await response.json();
    records=Array.isArray(data)?data:(data.records||[]);
    try{
      const meta=await fetch(META_URL);
      if(meta.ok){
        const m=await meta.json();
        datasetNames=Object.fromEntries((m.dataset_sources||[]).map(source=>[source.dataset_key,source.title]));
        const review=m.coordinate_quality?.review_required||0;
        const missing=m.coordinate_quality?.missing_or_invalid||0;
        el("metadata").textContent="Última atualização: "+(m.generated_at||"não informada")+" · Registros: "+fmt(m.records||records.length)+" · Download GBIF: "+(m.download_key||"não informado")+" · DOI: "+(m.download_doi||"não informado")+" · Coordenadas em revisão ou ausentes: "+fmt(review+missing);
        renderTransparency(m);
      }
    }catch(metaError){
      el("metadata").textContent="Metadados complementares indisponíveis nesta sessão.";
    }
    populateFilters();
    ["speciesFilter","yearStart","yearEnd","monthFilter","sourceFilter","municipalityFilter"].forEach(id=>el(id).addEventListener("change",render));
    el("clearFilters").addEventListener("click",()=>{
      ["speciesFilter","yearStart","yearEnd","monthFilter","sourceFilter","municipalityFilter"].forEach(id=>el(id).value="");
      render();
    });
    render();
    el("dataStatus").textContent=fmt(records.length)+" registros no arquivo processado.";
  }catch(error){
    el("mapStatus").textContent="Dados ainda não publicados";
    el("dataStatus").textContent=error.message+" A interface está pronta, mas não exibe valores demonstrativos.";
  }
}

// Inicializa o mapa, carrega os dados e renderiza o painel.
load();
