"""Prepares the Microsoft Store package from dist/Pounceling. The Store signs it, no certificate needed.

python packaging/msix.py            writes dist/msix (manifest, logos, app files)
Then, on Windows: makeappx pack /d dist/msix /p Pounceling.msix

The three identity values come from Partner Center > Product identity:
STORE_NAME, STORE_PUBLISHER (CN=...) and STORE_PUBLISHER_NAME.
"""
import os
import re
import shutil

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "dist", "msix")
MANIFEST = """<?xml version="1.0" encoding="utf-8"?>
<Package xmlns="http://schemas.microsoft.com/appx/manifest/foundation/windows10"
         xmlns:uap="http://schemas.microsoft.com/appx/manifest/uap/windows10"
         xmlns:desktop="http://schemas.microsoft.com/appx/manifest/desktop/windows10"
         xmlns:rescap="http://schemas.microsoft.com/appx/manifest/foundation/windows10/restrictedcapabilities"
         IgnorableNamespaces="uap desktop rescap">
  <Identity Name="{name}" Publisher="{publisher}" Version="{version}.0" ProcessorArchitecture="x64" />
  <Properties>
    <DisplayName>Pounceling</DisplayName>
    <PublisherDisplayName>{publisher_name}</PublisherDisplayName>
    <Logo>logos\\store.png</Logo>
  </Properties>
  <Dependencies>
    <TargetDeviceFamily Name="Windows.Desktop" MinVersion="10.0.17763.0" MaxVersionTested="10.0.26100.0" />
  </Dependencies>
  <Resources><Resource Language="en-us" /><Resource Language="tr-tr" /></Resources>
  <Applications>
    <Application Id="Pounceling" Executable="app\\Pounceling.exe" EntryPoint="Windows.FullTrustApplication">
      <uap:VisualElements DisplayName="Pounceling" Description="A cat for your cursor"
                          BackgroundColor="transparent" Square150x150Logo="logos\\150.png" Square44x44Logo="logos\\44.png" />
      <Extensions>
        <desktop:Extension Category="windows.startupTask" Executable="app\\Pounceling.exe" EntryPoint="Windows.FullTrustApplication">
          <desktop:StartupTask TaskId="Pounceling" Enabled="false" DisplayName="Pounceling" />
        </desktop:Extension>
      </Extensions>
    </Application>
  </Applications>
  <Capabilities><rescap:Capability Name="runFullTrust" /></Capabilities>
</Package>
"""


def main():
    with open(os.path.join(ROOT, "pounceling", "__init__.py"), encoding="utf-8") as f:
        version = re.search(r'"(.+)"', f.read()).group(1)
    os.makedirs(os.path.join(OUT, "logos"), exist_ok=True)
    shutil.copytree(os.path.join(ROOT, "dist", "Pounceling"), os.path.join(OUT, "app"), dirs_exist_ok=True)
    logo = Image.open(os.path.join(ROOT, "packaging", "pounceling-mac.png")).convert("RGBA")
    for name, size in (("store", 50), ("44", 44), ("44.targetsize-256_altform-unplated", 256), ("150", 150)):
        logo.resize((size, size), Image.LANCZOS).save(os.path.join(OUT, "logos", name + ".png"))
    with open(os.path.join(OUT, "AppxManifest.xml"), "w", encoding="utf-8") as f:
        f.write(MANIFEST.format(version=version, name=os.environ.get("STORE_NAME") or "Pounceling.Local",
                                publisher=os.environ.get("STORE_PUBLISHER") or "CN=Pounceling",
                                publisher_name=os.environ.get("STORE_PUBLISHER_NAME") or "Pounceling"))
    print("ready:", OUT)


if __name__ == "__main__":
    main()
