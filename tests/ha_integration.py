"""Проверка с Home Assistant Core и локальным gt_host без физической платы."""
import asyncio
import os
from ipaddress import ip_address
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile

import aiohttp
from homeassistant import bootstrap, core, loader

from homeassistant.helpers import entity_registry
from homeassistant.exceptions import HomeAssistantError
from homeassistant.components.brands import _read_brand_file

ROOT = Path(__file__).resolve().parents[1]


def port(kind):
    with socket.socket(socket.AF_INET, kind) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


async def test(folder, host, server, count):
    hass = core.HomeAssistant(folder)
    loader.async_setup(hass)
    hass.config.skip_pip = True
    try:
        assert await bootstrap.async_from_config_dict({}, hass)
        await hass.async_start()
        flow = hass.config_entries.flow
        services = await loader.async_get_zeroconf(hass)
        service_type = "_http._tcp.local."
        assert {"domain":"gyvertwink", "name":"gyvertwink*"} in services[service_type]

        async def discover(name):
            ip = ip_address("127.0.0.1")
            info = ZeroconfServiceInfo(
                ip_address=ip, ip_addresses=[ip], port=int(host.split(":")[1]),
                hostname="gyvertwink.local.", type=service_type, name=name+"."+service_type,
                properties={})
            return await flow.async_init("gyvertwink", context={"source":"zeroconf"}, data=info)

        assert (await discover("other"))["reason"] == "not_supported"
        advertised = "gyvertwink-123abc" if count == 54 else "gyvertwink"
        if count == 54:
            wrong = await discover("gyvertwink-ffffff")
            mismatch = await flow.async_configure(wrong["flow_id"], {})
            assert mismatch["errors"]["base"] == "wrong_device"
            flow.async_abort(wrong["flow_id"])
            manual = await flow.async_init("gyvertwink", context={"source":"user"}, data={"host":host})
            await hass.async_block_till_done()
            old = manual["result"]
            hass.config_entries.async_update_entry(old, unique_id=None)
            await old.runtime_data.async_refresh()
            assert old.unique_id == "123abc"
            hass.config_entries.async_update_entry(old, data={"host":"http://127.0.0.1:1","token":""})
            assert (await discover(advertised))["reason"] == "already_configured"
            await hass.async_block_till_done()
            assert old.data["host"] == "http://"+host
            await hass.config_entries.async_remove(old.entry_id)
            await hass.async_block_till_done()
        found = await discover(advertised)
        assert found["step_id"] == "confirm", found
        assert "http://"+host == found["description_placeholders"]["host"]
        assert "host" not in found["data_schema"].schema
        flow.async_abort(found["flow_id"])
        form = await flow.async_init("gyvertwink", context={"source":"user"})
        assert form["type"] == "form", form
        # Открываем окно обслуживания только на тестовом процессе.
        server.stdin.write(b"BUTTON3\n")
        server.stdin.flush()
        await asyncio.sleep(.2)
        token = "Test-Local-123"
        async with aiohttp.ClientSession() as session:
            async with session.post(f"http://{host}/api/auth",data={"token":token},
                                    headers={"X-Requested-With":"GyverTwink"}) as response:
                assert response.status == 200
        form = await flow.async_configure(form["flow_id"], {"host":host})
        assert form["errors"]["base"]=="invalid_auth", form
        values = {"host":host, "token":token}
        flow.async_abort(form["flow_id"])
        found = await discover(advertised)
        result = await flow.async_configure(found["flow_id"], {"token": token})
        assert result["type"] == "create_entry", result
        await hass.async_block_till_done()
        entry = result["result"]
        print("Entry",entry.state,flush=True)
        assert entry.state.value=="loaded"
        assert (await discover(advertised))["reason"] == "already_configured"
        if count == 54:
            assert entry.unique_id == "123abc"
            hass.config_entries.async_update_entry(entry, data={"host":"http://127.0.0.1:1","token":token})
            moved = await discover(advertised)
            assert moved["step_id"] == "confirm" and entry.data["host"].endswith(":1")
            confirmed = await flow.async_configure(moved["flow_id"], {"token":token})
            assert confirmed["type"] == "abort" and entry.data["host"] == "http://"+host, confirmed
            await hass.async_block_till_done()
        duplicate = await flow.async_init("gyvertwink",context={"source":"user"},data=values)
        assert duplicate["reason"]=="already_configured",duplicate
        reconfig = await flow.async_init("gyvertwink",context={"source":"reconfigure",
                                         "entry_id":entry.entry_id},data=values)
        assert reconfig["reason"]=="reconfigure_successful", reconfig
        await hass.async_block_till_done()
        coord = entry.runtime_data

        def entity(domain):
            return hass.states.async_entity_ids(domain)[0]

        async def service(domain, action, **data):
            await hass.services.async_call(domain, action, {"entity_id":entity(domain),**data}, blocking=True)
            await hass.async_block_till_done()

        async with aiohttp.ClientSession() as session:
            async with session.post(f"http://{host}/api/set", data={"bright":91},
                                    headers={"X-Requested-With":"GyverTwink","X-GT-Token":token}) as response:
                assert response.status == 200
        await coord.async_refresh()
        assert hass.states.get(entity("light")).attributes["brightness"]==91
        await service("light","turn_off")
        assert hass.states.get(entity("light")).state == "off"
        integration = await loader.async_get_integration(hass, "gyvertwink")
        assert integration.has_branding
        for image in ("icon.png", "logo.png", "icon@2x.png", "dark_logo.png"):
            assert _read_brand_file(Path(integration.file_path)/"brand", image), image

        def lookup(domain, key):
            uid = f"{entry.entry_id}_{key}"
            return entity_registry.async_get(hass).async_get_entity_id(domain, "gyvertwink", uid)

        choices = hass.states.get(entity("select")).attributes["options"]
        assert len(choices) == count
        if count == 54:
            for n in range(50,54):
                await service("select", "select_option", option=choices[n])
                assert coord.data["cur"] == n
                assert hass.states.get(lookup("number","speed")).state == "unavailable"
            assert choices[53] == "53. Ночник"
        await service("select", "select_option", option=choices[13])
        assert coord.data["cur"] == 13 and not coord.data["power"]
        for key, value in (("speed", 0), ("scale", 255), ("offMin", 123)):
            await service("number", "set_value", entity_id=lookup("number", key), value=value)
            assert float(hass.states.get(lookup("number", key)).state) == value
        for key in ("fav", "offOn"):
            for action, expected in (("turn_on", "on"), ("turn_off", "off")):
                await service("switch", action, entity_id=lookup("switch", key))
                assert hass.states.get(lookup("switch", key)).state == expected
        registry = entity_registry.async_get(hass)
        assert "Активный эффект" in hass.states.get(entity("select")).name
        for key, value in (("maxMa", 1800), ("ledAm", 100), ("maxMa", 0), ("maxMa", 1500)):
            field = lookup("number", key)
            assert registry.async_get(field).entity_category == "config"
            assert hass.states.get(field).attributes["max"] == (coord.data["ledMax"] if key == "ledAm" else 25500)
            await service("number", "set_value", entity_id=field, value=value)
            assert (await coord.client.state())[key] == value
            assert registry.async_get(lookup("sensor", key)).hidden
        # Имитируем запись и видимые датчики версии 1.1.0.
        for key in ("maxMa", "ledAm"):
            registry.async_update_entity(lookup("sensor", key), hidden_by=None)
        hass.config_entries.async_update_entry(entry, minor_version=1)
        await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()
        assert entry.minor_version == 2
        coord = entry.runtime_data
        for key in ("maxMa", "ledAm"):
            assert registry.async_get(lookup("sensor", key)).hidden
            assert int(hass.states.get(lookup("sensor", key)).state) == coord.data[key]
        await coord.client.request("effect", {"n": 12, "show": 1})
        try:
            await coord.edit_effect("speed", 99)
        except HomeAssistantError:
            assert coord.data["cur"] == 12
            assert (await coord.client.request("effect?n=13"))["speed"] == 0
        else:
            raise AssertionError("Ожидался отказ при смене эффекта")
        number, name = (35, "Фейерверк") if count > 35 else (25, "Дыхание")
        await service("light","turn_on",brightness=127,effect=f"{number}. {name}")
        assert coord.data["cur"]==number and coord.data["bright"]==127 and coord.data["power"]
        assert len(hass.states.get(entity("light")).attributes["effect_list"]) == count
        await service("switch","turn_on")
        assert hass.states.get(entity("switch")).state=="on"
        await service("number","set_value",value=17)
        assert coord.data["period"] == 17
        await coord.command(("scenes/save",{"slot":0,"name":"Окно","map":0}))
        await hass.async_block_till_done()
        await service("button","press")
        assert coord.data["cur"]!=number
        await service("scene","turn_on")
        assert coord.data["cur"]==number
        await coord.command(("scenes/delete",{"slot":0}))
        await hass.async_block_till_done()
        assert hass.states.get(entity("scene")).state=="unavailable"
        assert await hass.config_entries.async_unload(entry.entry_id)
        print("OK:",count,"effects, token, duplicate, config flow, light, brightness, effect, switch, number, next, scenes, unload")
    finally:
        await hass.async_stop()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        shutil.copytree(ROOT/"custom_components",Path(folder)/"custom_components")
        sys.path.insert(0,folder)
        web=port(socket.SOCK_STREAM)
        env=dict(os.environ,GT_WEB_PORT=str(web),GT_FS_DIR=folder)
        with subprocess.Popen([sys.argv[1] if len(sys.argv)>1 else ROOT.parent/"GyverTwink_MrBasileus/tests/gt_host",str(port(socket.SOCK_DGRAM))],
                              env=env,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL) as server:
            try:
                asyncio.run(test(folder,f"127.0.0.1:{web}",server,int(sys.argv[2]) if len(sys.argv)>2 else 54))
            finally:
                server.terminate()
