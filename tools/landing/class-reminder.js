(() => {
  const root = document.getElementById("sg-lesson-story");
  const one = selector => root.querySelector(selector);
  const preview = root.closest("[data-landing-preview]");
  const pageHeader = preview ? preview.querySelector("header.nav") : document.querySelector("header.nav");
  const headerHeight = () => pageHeader ? pageHeader.getBoundingClientRect().height : 0;
  const shortScreen = window.matchMedia("(max-width:420px) and (max-height:640px)");
  const scrollSource = preview || window;
  const scene = one(".scroll-scene"), pin = one(".workbench");
  const reader = one(".reader");
  const pages = [...reader.querySelectorAll("article")];
  const nodes = Object.fromEntries([...root.querySelectorAll("[data-node]")].map(el => [el.dataset.node, el]));
  const actions = ["See the report →","Find the gap →","Set the rule →","Replay the failure →","Verify the fix →","Start again ↺"];
  const dots = pages.map(() => one(".step-trail").appendChild(document.createElement("i")));
  const zone = "Europe/Berlin";
  const localTime = new Intl.DateTimeFormat("en-GB", {timeZone:zone,hour:"2-digit",minute:"2-digit",hourCycle:"h23"});
  const fixtures = [
    {date:"2025-03-26",label:"26 Mar",lessonUTC:"2025-03-26T17:00:00Z"},
    {date:"2025-04-02",label:"2 Apr",lessonUTC:"2025-04-02T16:00:00Z"}
  ];
  const minute = 60000;
  const week = 7 * 24 * 60 * minute;
  const firstLesson = Date.parse(fixtures[0].lessonUTC);

  function schoolEvening(date) {
    // These two fixture dates each have one 18:00 in Europe/Berlin.
    const midnight = Date.parse(date + "T00:00:00Z");
    for (let hour = 0; hour < 24; hour++) {
      const instant = midnight + hour * 60 * minute;
      if (localTime.format(instant) === "18:00") return instant;
    }
    throw new Error("No school evening on the fixture date");
  }
  function verify(fixed) {
    return fixtures.map((fixture,index) => {
      const scheduledLesson = fixed ? schoolEvening(fixture.date) : firstLesson + index * week;
      const sent = scheduledLesson - 15 * minute;
      const expected = Date.parse(fixture.lessonUTC) - 15 * minute;
      return {label:fixture.label, local:localTime.format(sent), utc:new Date(sent).toISOString().slice(11,16), pass:sent === expected};
    });
  }

  const sheet = one(".sheet"), layer = one(".links g");
  const links = new Map();
  let step = -1, stride = 1, ready = false, selected = "notifications", rows = [];

  function topology() {
    const graph = [
      ["school","notifications","operation"],["notifications","student","operation"],
      ["school","series"],["notifications","zone"],["notifications","reminder"],
      ["series","reminder"],["reminder","baseCheck"],["baseCheck","old","pass"]
    ];
    if (step >= 1) graph.push(["student","signal"]);
    if (step >= 2) graph.push(["series","zone"],["signal","zone",step===2?"alert":""]);
    if (step >= 3) graph.push(["zone","localTime",nodes.zone.dataset.tone],["reminder","localTime"]);
    if (step >= 4) graph.push(["localTime","check",nodes.check.dataset.tone]);
    if (step === 5) graph.push(["check","result",nodes.result.dataset.tone]);
    return graph;
  }

  const traces = {old:["series","reminder","baseCheck","old"],result:["zone","localTime","check","result"]};
  const traceRoutes = [
    [],
    ["student/signal"],
    ["signal/zone"],
    ["zone/localTime"],
    ["localTime/check"],
    ["zone/localTime","localTime/check","check/result"]
  ];
  const traceFocus = ["notifications","signal","zone","zone","check","result"];
  const traceColors = ["","alert","alert","new","alert","pass"];
  const traceLayer = one(".scroll-trace"), tracePaths = one(".trace-segments"), traceTip = one(".trace-tip");
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  const segments = new Map();
  let traceStage = -1, traceFraction = 0;

  function renderTrace(stage,fraction) {
    traceStage = stage;
    traceFraction = Math.max(0,Math.min(1,Number.isFinite(fraction) ? fraction : 0));
    const route = selected === traceFocus[stage] ? traceRoutes[stage] : [];
    const visible = route.filter(key => links.has(key));
    for (const [key,segment] of segments) {
      if (!visible.includes(key)) {
        segment.guide.classList.remove("trace-guide");
        segment.path.remove();
        segments.delete(key);
      }
    }
    traceTip.setAttribute("visibility","hidden");
    if (!visible.length) return;
    traceLayer.dataset.tone = traceColors[stage];
    let length = 0;
    for (const key of visible) {
      const guide = links.get(key);
      let segment = segments.get(key);
      if (!segment) {
        const path = document.createElementNS("http://www.w3.org/2000/svg","path");
        path.dataset.segment = key;
        path.setAttribute("pathLength","1");
        path.setAttribute("stroke-dasharray","1 1");
        tracePaths.append(path);
        segment = {path,guide,geometry:null,length:0};
        segments.set(key,segment);
      }
      const geometry = guide.getAttribute("d");
      if (geometry !== segment.geometry) {
        segment.path.setAttribute("d",geometry);
        segment.geometry = geometry;
        segment.length = guide.getTotalLength();
      }
      guide.classList.add("trace-guide");
      length += segment.length;
    }
    const complete = reduceMotion.matches || traceFraction === 1;
    let remaining = length * traceFraction;
    for (const key of visible) {
      const {path,guide,length:distance} = segments.get(key);
      const covered = complete ? distance : Math.min(distance,Math.max(0,remaining));
      const ratio = distance > 0 ? covered/distance : 0;
      path.style.strokeDashoffset = String(1-ratio);
      path.style.visibility = ratio > 0 ? "visible" : "hidden";
      path.classList.toggle("complete",ratio >= 1);
      if (ratio>0 && ratio<1 && !reduceMotion.matches) {
        const pos = guide.getPointAtLength(covered);
        const before = guide.getPointAtLength(Math.max(0,covered-0.6));
        const angle = Math.atan2(pos.y-before.y,pos.x-before.x)*180/Math.PI;
        traceTip.setAttribute("transform","translate("+pos.x+" "+pos.y+") rotate("+angle+")");
        traceTip.setAttribute("visibility","visible");
      }
      remaining -= distance;
    }
  }
  reduceMotion.addEventListener("change",()=>renderTrace(traceStage,traceFraction));
  function selectedEdge(from,to) {
    const trace=traces[selected];
    if(!trace) return from===selected || to===selected;
    return trace.indexOf(from)>=0 && trace[trace.indexOf(from)+1]===to;
  }

  function edges(active) {
    const canvas = sheet.getBoundingClientRect();
    function bounds(el) {
      const r = el.getBoundingClientRect();
      const x = r.left - canvas.left, y = r.top - canvas.top;
      return {x,y,right:x+r.width,bottom:y+r.height,cx:x+r.width/2,cy:y+r.height/2,w:r.width,h:r.height};
    }
    for (const [from,to,tone] of active) {
      const edgeId = from + "/" + to;
      let line = links.get(edgeId);
      if (!line) {
        line = document.createElementNS("http://www.w3.org/2000/svg","path");
        line.dataset.edge = edgeId;
        line.setAttribute("pathLength","1");
        if (ready) line.classList.add("arrived");
        links.set(edgeId,line);
        layer.append(line);
      }
      const s=bounds(nodes[from]), t=bounds(nodes[to]);
      let path;
      if (tone === "operation") {
        const label=one(from==="school"?".schedule":".send"), gap=t.x-s.right;
        const mid=(s.right+t.x)/2;
        label.style.left=mid+"px";
        if(gap < 70) {
          label.style.width=Math.min(t.cx-s.cx-4,155)+"px";
          label.style.top=(s.y-7)+"px";
        } else {
          label.style.width=(gap-3)+"px";
          label.style.top=(s.cy-3)+"px";
        }
        path="M "+(s.right+3)+" "+s.cy+" H "+(t.x-3);
      } else if (edgeId==="notifications/reminder") {
        const channel=(s.x+t.right)/2;
        const port=t.x+t.w*.75, approach=t.y-8;
        path="M "+s.x+" "+(s.cy+7)+" H "+channel+" V "+approach+" H "+port+" V "+(t.y-2);
      } else if (edgeId==="signal/zone") {
        const channel=(s.x+t.right)/2;
        path="M "+s.x+" "+s.cy+" H "+channel+" V "+t.cy+" H "+(t.right+2);
      } else if (edgeId==="series/zone" || edgeId==="reminder/localTime") {
        const y=s.y+Math.min(s.h,t.h)/2;
        const channel=(s.right+t.x)/2;
        if (edgeId==="series/zone" && t.x-s.right>24) {
          path="M "+s.right+" "+y+" H "+(channel-4)+" q 4 -7 8 0 H "+(t.x-2);
        } else {
          path="M "+s.right+" "+y+" H "+(t.x-2);
        }
      } else {
        path="M "+s.cx+" "+s.bottom+" V "+(t.y-2);
      }
      line.setAttribute("d",path);
      line.dataset.tone=tone||"";
      line.classList.toggle("connected",selectedEdge(from,to));
    }
    const visible = new Set(active.map(([from,to])=>from+"/"+to));
    for(const [edgeId,line] of links) if(!visible.has(edgeId)) {line.remove();links.delete(edgeId);}
    renderTrace(step,traceStage===step ? traceFraction : 0);
  }

  function save() {
    if (!preview) return;
    window.openai?.setWidgetState?.({modelContent:{example:"berlin-page-scroll",step:step+1,node:selected},privateContent:{step,selected,fraction:traceFraction}})?.catch(()=>{});
  }
  function inspect(id) {
    if (!nodes[id] || nodes[id].hidden) return;
    selected=id;
    const descriptions={
      school:"The school sets the class schedule and shares it with the notification service. It decides which local time to promise students.",
      notifications:"The notification service receives the schedule, calculates the send time for each class and sends the student a reminder.",
      student:step===0?"The student receives a reminder about the next class. The school has scheduled it for 18:00.":"The student reports receiving a late reminder for the class on 2 April.",
      series:"The school specified Wednesdays at 18:00. The first revision left the time zone open.",
      reminder:"The service must send a reminder 15 minutes before class. The March log records one send.",
      baseCheck:"The first check compares the class time on 26 March with the recorded send time. The difference is 15 minutes.",
      localTime:"The Berlin class starts at 18:00 on both dates. The reminder must go out at 17:45 local time, even as Berlin’s UTC offset changes.",
      old:"On 26 March 2025, 16:45 UTC was 17:45 in Berlin. This single send is the evidence for the first revision.",
      signal:"The student reports receiving the reminder at 18:45 on 2 April. Class had started at 18:00 in Berlin.",
      zone:step<2?"The school checked one Wednesday in March. The first revision has no example after the clock change.":step===2?"The school used local time. The scheduler repeated the send 168 hours later. The specification was silent on how to calculate each new date.":"The school chose Europe/Berlin for the whole series. The service resolves each class time in that zone, then subtracts 15 minutes.",
      check:"The same criterion is checked on both dates. "+rows.map(r=>r.label+" · "+r.local+(r.pass?" ✓":" ✕")).join(" / "),
      result:"The demo scheduler recorded both sends. Revision 2 requires 17:45 Berlin time on both Wednesdays."
    };
    const graph=topology(), adjacent=new Set();
    for(const [from,to] of graph) {
      if(selectedEdge(from,to)){adjacent.add(from);adjacent.add(to);}
    }
    for(const [key,el] of Object.entries(nodes)) {
      el.setAttribute("aria-pressed",String(key===id));
      el.classList.toggle("related",adjacent.has(key));
    }
    one("[data-kind]").textContent="Inspector · "+nodes[id].querySelector("small").textContent;
    one("[data-name]").textContent=nodes[id].querySelector("strong").textContent;
    one("[data-detail]").textContent=descriptions[id];
    one(".receipt").hidden=id!=="result";
    edges(graph);
  }
  const closeInspector = one(".inspector-close");
  let inspectedAt = null;
  function dismissInspector(focus) {
    const wasOpen=pin.classList.contains("detail-open");
    pin.classList.remove("detail-open");
    if(wasOpen && focus) nodes[selected]?.focus({preventScroll:true});
  }
  for (const [id,el] of Object.entries(nodes)) el.addEventListener("click",()=>{
    inspect(id);
    inspectedAt = scrollTop();
    pin.classList.add("detail-open");
    if(closeInspector.getClientRects().length) closeInspector.focus({preventScroll:true});
    save();
  });
  closeInspector.addEventListener("click",()=>dismissInspector(true));
  function entry(el) {
    el.classList.remove("arrived");
    void el.offsetWidth;
    el.classList.add("arrived");
  }
  function setStep(index, persist) {
    if (!Number.isInteger(index) || index < 0 || index >= pages.length || index === step) return;
    dismissInspector(false);
    const prior = step;
    step = index;
    root.dataset.step = String(step);
    rows = step >= 4 ? verify(step === 5) : [];
    const passed = rows.length > 0 && rows.every(row => row.pass);
    const isVerified = step === 5 && passed;
    const show = {school:true,notifications:true,student:true,series:true,signal:step>=1,reminder:true,zone:true,localTime:step>=3,baseCheck:true,old:true,check:step>=4,result:step===5};
    one("[data-no-signal]").hidden=step>=1;
    for (const [id,el] of Object.entries(nodes)) {
      const newlyVisible = el.hidden && show[id];
      el.hidden = !show[id];
      if (ready && newlyVisible) entry(el);
    }
    nodes.signal.dataset.tone = isVerified ? "archived" : "alert";
    nodes.signal.querySelector("small").textContent = isVerified ? "Original report" : "Student report";
    const slot = step < 2 ? ["missing","Requirement · missing","Time zone for the series"]
      : step === 2 ? ["alert","Spec gap","Which time zone?"]
      : [isVerified?"pass":"new","Requirement · run2","18:00 Berlin time"];
    nodes.zone.dataset.tone = slot[0];
    nodes.zone.querySelector("small").textContent = slot[1];
    nodes.zone.querySelector("strong").textContent = slot[2];
    if (ready && prior !== -1 && [2,3,5].includes(step)) entry(nodes.zone);
    nodes.check.dataset.tone = passed ? "pass" : "alert";
    nodes.localTime.dataset.tone = isVerified ? "pass" : "new";
    if (rows.length) {
      nodes.check.querySelector("small").textContent = "Check · run2 · " + rows.filter(r=>r.pass).length + "/2";
      nodes.check.querySelector("strong").textContent = "Check both sends";
      if (step === 5) {
        nodes.result.dataset.tone = passed ? "pass" : "alert";
        const receipt = one(".receipt");
        receipt.replaceChildren();
        for (const row of rows) {
          const span = document.createElement("span");
          span.textContent = row.label + " · " + row.utc + " UTC → " + row.local + " in Berlin";
          receipt.append(span);
        }
      }
    }
    const counter = "Step " + (step+1) + " of " + pages.length;
    one("[data-counter]").textContent = counter;
    one("[data-revision]").textContent = step<3 ? "Revision 1" : isVerified ? "Revision 2 · criterion verified" : "Revision 2";
    dots.forEach((dot,i) => dot.classList.toggle("filled",i<=step));
    one(".prev").disabled = !step;
    one(".next").textContent = actions[step];
    pages.forEach((p,i)=>p.setAttribute("aria-hidden",String(i!==step)));
    inspect(["notifications","signal","zone","zone","check","result"][step]);
    one(".live").textContent = counter + ". " + pages[step].querySelector("h3").textContent + ". " + nodes.zone.querySelector("strong").textContent;
    if (persist) save();
  }
  const scrollTop = () => preview ? preview.scrollTop : window.scrollY;
  const viewportTop = () => (preview ? preview.getBoundingClientRect().top + preview.clientTop : 0) + headerHeight();
  const pinTop = () => !preview && shortScreen.matches ? 0 : viewportTop();
  const sceneStart = () => scrollTop() + scene.getBoundingClientRect().top - pinTop();
  const clamp = (value,min,max) => Math.max(min,Math.min(max,value));
  let frame = 0, previousStart = 0, lastHeight = 0, lastWidth = 0, lastPinHeight = 0;

  function syncScroll() {
    frame = 0;
    const bounds = scene.getBoundingClientRect();
    if(!preview && pageHeader) pageHeader.classList.toggle("case-offscreen",shortScreen.matches && bounds.top<=headerHeight() && bounds.bottom>headerHeight());
    const position = clamp((pinTop()-bounds.top)/stride,0,pages.length);
    const index = Math.min(pages.length-1,Math.floor(position));
    setStep(index,false);
    if(inspectedAt!==null && Math.abs(scrollTop()-inspectedAt)>18) {
      inspectedAt=null;
      dismissInspector(false);
      if(selected!==traceFocus[index]) inspect(traceFocus[index]);
    }
    const fraction = clamp((position-index-.06)/.8,0,1);
    renderTrace(index,fraction);
    root.dataset.fraction=fraction.toFixed(3);
    dots.forEach((dot,i)=>dot.style.setProperty("--completion",i<index?"100%":i===index?(100*clamp(position-index,0,1)).toFixed(1)+"%":"0%"));
  }
  function requestSync() {
    if (!frame) frame=requestAnimationFrame(syncScroll);
  }
  function go(index,fraction=.95) {
    if(!Number.isInteger(index)||index<0||index>=pages.length) return;
    const progress=index+.06+.8*clamp(fraction,0,1);
    scrollSource.scrollTo({top:sceneStart()+progress*stride,behavior:"instant"});
    syncScroll();
  }
  function measure() {
    const navHeight = headerHeight();
    const height = (preview ? preview.clientHeight : window.innerHeight) - navHeight;
    (preview || document.documentElement).style.setProperty("--case-nav-height", navHeight + "px");
    const width=root.clientWidth;
    if(!height||!width) return;
    const resized=lastHeight && (height!==lastHeight||width!==lastWidth);
    const previousPhase=(scrollTop()-previousStart)/stride;
    root.style.setProperty("--viewport-h",height+"px");
    root.classList.toggle("tight",height<=735);
    const nextStride=Math.round(clamp(height*.69,300,690));
    const travel=nextStride*pages.length;
    const pinHeight=pin.offsetHeight;
    if(lastHeight!==height||lastWidth!==width||lastPinHeight!==pinHeight) {
      stride=nextStride;
      root.style.setProperty("--travel",travel+"px");
      root.style.setProperty("--pin-height",pinHeight+"px");
      scene.style.height=(travel+pinHeight)+"px";
      scene.dataset.stride=String(stride);
      lastWidth=width;lastHeight=height;lastPinHeight=pinHeight;
    }
    previousStart=sceneStart();
    if(resized && previousPhase>0 && previousPhase<pages.length && !preview?.matches(":active")) {
      scrollSource.scrollTo({top:previousStart+previousPhase*stride,behavior:"instant"});
    }
    edges(topology());
    syncScroll();
  }
  function restore(state) {
    if(!preview) return;
    const value=state?.privateContent;
    if(!value || !Number.isInteger(value.step) || value.step<0 || value.step>=pages.length) return;
    if(value.step!==step) go(value.step,Number.isFinite(value.fraction)?value.fraction:1);
    if(value.selected && value.selected!==selected) inspect(value.selected);
  }
  function resolveOutcomesLink() {
    if (!document.getElementById("outcomes")) root.querySelectorAll(".outcomes-link").forEach(link=>{link.href="https://specgraph.tech/#outcomes";});
  }
  if (document.readyState==="loading") document.addEventListener("DOMContentLoaded",resolveOutcomesLink,{once:true});
  else resolveOutcomesLink();
  scrollSource.addEventListener("scroll",requestSync,{passive:true});
  scrollSource.addEventListener("scrollend",save,{passive:true});
  window.addEventListener("resize",measure);
  window.addEventListener("pageshow",requestSync);
  one(".prev").addEventListener("click",()=>go(Math.max(0,step-1)));
  one(".next").addEventListener("click",()=>go((step+1)%pages.length));
  one("[data-replay]").addEventListener("click",()=>{
    scrollSource.scrollTo({top:scrollTop()+one(".lead").getBoundingClientRect().top-viewportTop(),behavior:"instant"});
    syncScroll();
    one(".next").focus({preventScroll:true});
  });
  root.addEventListener("keydown",event=>{
    if(event.key==="Escape") {dismissInspector(true);return;}
    if(event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
    if(event.key==="ArrowLeft"||event.key==="ArrowRight"){
      event.preventDefault();
      go(clamp(step+(event.key==="ArrowRight"?1:-1),0,pages.length-1));
    }
  });
  const receipt=one("[data-final-receipt]");
  for(const row of verify(true)) {
    const item=document.createElement("p");
    item.textContent=row.label+" 2025 · "+row.utc+" UTC → "+row.local+" in Berlin";
    receipt.append(item);
  }
  setStep(0,false);measure();ready=true;
  const observer=new ResizeObserver(measure);
  if (pageHeader) observer.observe(pageHeader);
  observer.observe(pin);observer.observe(one(".diagram"));observer.observe(one(".lead"));
  if(preview) observer.observe(preview);
  for(const n of Object.values(nodes)) observer.observe(n);
  restore(window.openai?.widgetState);
  window.addEventListener("openai:set_globals",event=>restore(event.detail?.globals?.widgetState));
  document.fonts.ready.then(measure);
})();
