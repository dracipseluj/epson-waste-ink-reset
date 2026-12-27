# Third-party software and technical references

## Runtime downloads

The Windows launcher uses two pinned downloads. The repository does not bundle either archive. Check the SHA-256 values against the release pages when updating the launcher.

| File | Publisher and terms | SHA-256 |
| --- | --- | --- |
| [python-3.13.14-embed-amd64.zip](https://www.python.org/downloads/release/python-31314/) | Python Software Foundation, [PSF License v2 and incorporated software notices](https://docs.python.org/3.13/license.html) | `90b4e5b9898b72d744650524bff92377c367f44bd5fbd09e3148656c080ad907` |
| [epson_usb-0.1.2-py3-none-any.whl](https://pypi.org/project/epson-usb/0.1.2/#files) | © 2026 Onur Kesim and Ircama, [MIT license for the USB package](https://github.com/onur-kesim/epson-l3251-usb-reset/blob/1f4e282fe4c91319afb89444f7d88e280ca2d221/epson_usb/LICENSE) | `dc2ab3743c7ac8bd067a2757d172804b989a9772104d1c345ae98404f1946f9b` |

The USB package's license covers the extracted library. See the [permission discussion](https://github.com/Ircama/epson_print_conf/issues/35#issuecomment-5805756995). Keep the original license files and notices with any redistributed packages. The project’s no-resale and customer notice conditions apply only to original material covered by the Waste Ink Reset licence.

## Device profile and protocol sources

These projects informed the ET-2800 work. The launcher does not install them.

| Reference | Purpose | Upstream terms |
| --- | --- | --- |
| [epson_print_conf by Ircama](https://github.com/Ircama/epson_print_conf/blob/3dadb97305959ef645115d36cd04f6b7137c415c/epson_print_conf.py#L379) | ET-2800 counter locations, divisors and reference reset profile | [EUPL-1.2](https://github.com/Ircama/epson_print_conf/blob/3dadb97305959ef645115d36cd04f6b7137c415c/LICENSE) |
| [Pad Zero v0.4.1 by Damnitbran](https://github.com/Damnitbran/padzero/blob/v0.4.1/models.json#L1372) | Model cross-check. Its [database builder](https://github.com/Damnitbran/padzero/blob/v0.4.1/build_modeldb.py) draws on epson_print_conf, so both share a data source. | [AGPL-3.0-or-later](https://github.com/Damnitbran/padzero/blob/v0.4.1/README.md#licence) |
| [ReInkPy by Daniel Gerber](https://codeberg.org/atufi/reinkpy) | [Model definitions](https://github.com/firehills/reinkpy/blob/48f172762556fcab5cb9feec08465904cf5d51c9/reinkpy/epson.toml#L2392-L2403) and [D4 communication](https://github.com/firehills/reinkpy/blob/48f172762556fcab5cb9feec08465904cf5d51c9/reinkpy/d4.py#L228-L275) at the referenced mirror revision | [AGPL-3.0-or-later](https://github.com/firehills/reinkpy/blob/48f172762556fcab5cb9feec08465904cf5d51c9/pyproject.toml) |
| [Epson L3251 USB reset by Onur Kesim](https://github.com/onur-kesim/epson-l3251-usb-reset/tree/1f4e282fe4c91319afb89444f7d88e280ca2d221) | Background on the partial-reset observation for another model. The separate L3251 application is not installed or shipped. | [AGPL v3](https://github.com/onur-kesim/epson-l3251-usb-reset/blob/1f4e282fe4c91319afb89444f7d88e280ca2d221/LICENSE) for the application, separate MIT terms for epson_usb |

Windows supplies [WinUSB](https://learn.microsoft.com/windows-hardware/drivers/usbcon/using-winusb-api-to-communicate-with-a-usb-device). The D4 exit procedure refers to IEEE 1284.4-2000, section 5.3.2.

This independent project uses the Epson name to identify compatible hardware. Seiko Epson Corporation has not endorsed the project.

## Résumé français

Le lanceur télécharge séparément Python et epson-usb. Le module USB sous licence MIT et l’application L3251 sous AGPL ont des conditions distinctes. Les références techniques ont servi à étudier le profil, les échanges USB et la remontée des compteurs. Pad Zero reprend des données d’epson_print_conf. La licence de Waste Ink Reset réserve l’interdiction de revente et l’avis au client aux éléments originaux du projet. Les droits de tiers restent inchangés.

## epson-usb 0.1.2

MIT License

Copyright (c) 2026 Onur Kesim
Copyright (c) 2026 Ircama (his modifications and additions to this extraction,
relicensed under the MIT License with his permission:
https://github.com/Ircama/epson_print_conf/issues/35#issuecomment-5805756995)

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
