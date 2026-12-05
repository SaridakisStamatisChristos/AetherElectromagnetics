import json,os,socket,subprocess,sys,time,urllib.request
from pathlib import Path
import pytest
from aetherelectromagnetics.gallery import list_examples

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
