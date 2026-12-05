import json,os,socket,subprocess,sys,time,urllib.request
from pathlib import Path
import pytest
from aetherelectromagnetics.gallery import list_examples
from aetherelectromagnetics import load_run
from aetherelectromagnetics.views import probe,field_slice

@pytest.mark.browser
def test_real_browser_gallery(tmp_path):
    from playwright.sync_api import sync_playwright,expect
    with socket.socket() as s:s.bind(("127.0.0.1",0));port=s.getsockname()[1]
    base=f"http://127.0.0.1:{port}";log=tmp_path/"server.log"
    with log.open("w",encoding="utf-8") as output:
        server=subprocess.Popen([sys.executable,"-m","aetherelectromagnetics.cli","serve","--workspace",str(tmp_path/"workspace"),"--port",str(port)],stdout=output,stderr=subprocess.STDOUT)
        try:
            for _ in range(150):
                try:
                    with urllib.request.urlopen(base+"/api/v1/examples",timeout=1):break
                except OSError:
                    if server.poll() is not None:raise AssertionError(log.read_text(encoding="utf-8"))
                    time.sleep(.2)
            else:raise AssertionError("server failed to start")
            with sync_playwright() as pw:
                browser=pw.chromium.launch(headless=True)
                page=browser.new_page(viewport={"width":1280,"height":800});external=[];pageerrors=[];page.on("pageerror",lambda e:pageerrors.append(str(e)))
                def route(r):
                    if r.request.url.startswith(base+"/"):r.continue_()
                    else:external.append(r.request.url);r.abort()
                page.route("**/*",route)
                page.goto(base)
                expect(page.locator("#gallery option")).to_have_count(14,timeout=15000)
                out=Path(os.environ.get("AETHER_EVIDENCE_DIR",str(tmp_path)));out.mkdir(parents=True,exist_ok=True)
                for name in list_examples():
                    page.locator("#gallery").select_option(name)
                    page.locator("#new").click()
                    expect(page.locator("#status")).to_contain_text("Saved revision",timeout=15000)
                    data=json.loads(page.locator("#editor").input_value());data["title"]="Qualified "+name
                    m=data["model"];kind=m["kind"]
                    if kind=="coulomb":m["sources"][0]["charge_C"]*=1.1
                    elif kind=="uniform_e":m["field_V_m"][0]+=0.5
                    elif kind=="uniform_b":m["field_T"][0]+=0.0001
                    elif kind in ("wire","loop"):m["current_A"]*=1.1
                    elif kind in ("plane_wave","interface"):m["frequency_Hz"]*=1.1
                    elif kind=="electrostatic_fv2d":m["materials"][0]["eps_r"]*=1.1
                    elif kind=="magnetostatic_az2d":m["materials"][0]["mu_r"]*=1.1
                    elif kind in ("yee1d","tmz2d"):m["steps"]+=1
                    else:raise AssertionError(kind)
                    page.locator("#editor").fill(json.dumps(data));page.locator("#save").click()
                    expect(page.locator("#status")).to_contain_text("Saved revision 1",timeout=15000)
                    page.locator("#reopen").click()
                    expect(page.locator("#status")).to_have_text("Reopened revision 1",timeout=15000)
                    expect(page.locator("#revision")).to_contain_text("Revision 1")
                    assert json.loads(page.locator("#editor").input_value())["model"]==m
                    page.locator("#run").click()
                    expect(page.locator("#status")).to_contain_text("Loaded immutable run",timeout=45000)
                    page.locator("#format").select_option("svg")
                    page.locator("#export").click()
                    expect(page.locator("#status")).to_have_text("Export ready",timeout=15000)
                    expect(page.locator("#download")).to_be_visible(timeout=15000)
                    href=page.locator("#download").get_attribute("href");assert href
                    response=page.request.get(base+href if href.startswith("/") else href)
                    assert response.ok and b"<svg" in response.body()
                    page.screenshot(path=str(out/("gallery-"+name+".png")))
                    project_id=data["project_id"]
                    run_id=page.locator("#runs").input_value()
                    frozen=load_run(tmp_path/"workspace/projects"/project_id/"runs"/run_id)
                    if name=="layered-capacitor":
                        page.locator("#field").select_option("D_x_C_m2")
                        _,_,x,y,_,_=field_slice(frozen,"D_x_C_m2",0)
                        rows=[]
                        for i,j in [(i,j) for i in (0,len(x)//3,2*len(x)//3,len(x)-1) for j in (0,len(y)//2,len(y)-1)]:
                            page.locator("#px").fill(str(x[i]));page.locator("#py").fill(str(y[j]))
                            page.locator("#probeResult").evaluate("(el)=>el.textContent=''")
                            page.locator("#probe").click()
                            expect(page.locator("#probeResult")).not_to_have_text("",timeout=15000)
                            actual=json.loads(page.locator("#probeResult").inner_text())
                            expected=probe(frozen,"D_x_C_m2",0,float(x[i]),float(y[j]))
                            assert actual==expected
                            rows.append(actual)
                        (out/"browser-native-probes.json").write_text(json.dumps(rows,indent=2),encoding="utf-8")
                        valid=json.loads(page.locator("#editor").input_value())
                        invalid=json.loads(json.dumps(valid));invalid["model"]["materials"][0]["eps_r"]=-1
                        page.locator("#editor").fill(json.dumps(invalid))
                        expect(page.locator("#run")).to_be_disabled(timeout=15000)
                        page.locator("#editor").fill(json.dumps(valid))
                        expect(page.locator("#run")).to_be_enabled(timeout=15000)
                    presets={"layered-capacitor":("eps","[1,2,4,-1]"),
                             "poisson-manufactured":("grid","[[16,16],[32,32],[64,64]]"),
                             "polarized-wave":("frequency",None)}
                    if name in presets:
                        preset,values=presets[name]
                        page.locator("#sweepPreset").select_option(preset)
                        if values is not None:page.locator("#values").fill(values)
                        page.locator("#sweepResult").evaluate("(el)=>el.textContent=''")
                        page.locator("#sweep").click()
                        expect(page.locator("#sweepResult")).to_contain_text("run_id",timeout=60000)
                        result=json.loads(page.locator("#sweepResult").inner_text())
                        ok=[v for v in result if v["status"]=="OK"]
                        assert len(ok)==3 and len({v["run_id"] for v in ok})==3
                        if preset=="eps":assert result[-1]["status"]=="DOMAIN_ERROR"
                        for v in ok:assert load_run(tmp_path/"workspace/projects"/project_id/"runs"/v["run_id"]).status=="OK"
                        expect(page.locator("#canvas2")).to_be_visible(timeout=15000)
                        (out/("browser-sweep-"+preset+".json")).write_text(json.dumps(result,indent=2),encoding="utf-8")
                page.set_viewport_size({"width":720,"height":1000})
                page.screenshot(path=str(out/"studio-narrow.png"))
                page.set_viewport_size({"width":1920,"height":1080})
                page.screenshot(path=str(out/"studio-1920.png"))
                assert not external,external
                assert not pageerrors,pageerrors
                browser.close()
        finally:
            server.terminate()
            try:server.wait(timeout=10)
            except subprocess.TimeoutExpired:server.kill();server.wait()
