"""Terminal infographics for the Wi-Fi router article (MediaTek mt_wifi, Keenetic).

Every output line is real command output, run on 26 December 2026 against
text copies of the sources: the NVD API, the SAEnguine write-up (split into
one sentence per line), MediaTek's December 2026 security bulletin and the
KeeneticOS 5.2 release notes for the Keenetic Hero (KN-1011). Text is in
Italian, like the article.
"""

POST = "2027-01-01-router-wifi-patch-mediatek-mt-wifi-fritz-keenetic"

INFOGRAPHICS = [
    dict(
        name="wifi-patch-non-arriva",
        title="La patch c'è nei sorgenti di MediaTek. Nei firmware no.",
        subtitle="CVE-2025-20674, iniezione di pacchetti nel driver Wi-Fi mt_wifi: pubblicata a giugno 2025, ancora assente dai firmware 7.6.x esaminati a dicembre 2026.",
        blocks=[
            ("NVD · la vulnerabilità",
             '$ curl -s "$NVD?cveId=CVE-2025-20674" > cve.json\n'
             "$ jq -r '.vulnerabilities[0].cve.published' cve.json\n"
             '[[2025-06-02]]T03:15:24.737\n'
             "$ jq -r '.vulnerabilities[0].cve.metrics.cvssMetricV31[0].cvssData | \"\\(.baseScore) \\(.vectorString)\"' cve.json\n"
             '[[9.8]] CVSS:3.1/[[AV:N]]/AC:L/[[PR:N]]/UI:N/S:U/C:H/I:H/A:H   {{← da remoto}}'),
            ("Resoconto SAEnguine · 12 dicembre 2026",
             '$ grep -o "GL-MT6000) on firmware.*mt_wifi [0-9.]*[0-9]" saenguine.txt\n'
             'GL-MT6000) on firmware 4.11.4 (the latest stable release as of this publication), which ships [[mt_wifi 7.6.7.1]]\n'
             '$ grep -E "7.6.7.3 source has a fix|None of the 7.6.x|GL.iNet.s have the fix" saenguine.txt\n'
             "Mediatek's [[7.6.7.3 source has a fix]] (in that archive: mt_wifi/embedded/common/cmm_data.c, lines 6761-6771), and so does 8.3.1.2.\n"
             '[[None of the 7.6.x firmware]] I looked at, [[from any vendor]], contains it.\n'
             "Among the Wifi 7 builds, GL.iNet's have the fix and Xiaomi's BE5000 doesn't."),
        ],
        sources=["Dati: NVD, resoconto SAEnguine",
                 "(subjective.work), una frase per riga.",
                 "In blu le annotazioni, non output."],
    ),
    dict(
        name="keenetic-prima-del-bollettino",
        title="Stesso driver MediaTek: Keenetic ha distribuito la patch un mese prima del bollettino.",
        subtitle="CVE-2026-79062, heap overflow nel driver Wi-Fi raggiungibile prima dell'autenticazione. Note di rilascio di KeeneticOS per la Keenetic Hero (KN-1011) e bollettino di sicurezza di MediaTek.",
        blocks=[
            ("KeeneticOS 5.2 · note di rilascio, canale di sviluppo",
             '$ grep -B17 "CVE-2026-79062" keeneticos-5.2.txt | grep -E "^KeeneticOS|^[0-9/]{10}$|79062"\n'
             'KeeneticOS 5.2 Beta 3\n'
             '[[05/11/2026]]   {{← 5 novembre}}\n'
             '[[Updated the MediaTek wireless driver]] to address multiple vulnerabilities, including CVE-2026-68603, CVE-2026-68624 and [[CVE-2026-79062]]. [ SYS-1920 ]'),
            ("MediaTek · bollettino di sicurezza di dicembre 2026",
             '$ grep "^Published" mediatek-bulletin-2026-12.txt\n'
             'Published [[2026-12-07]] | Updated 2026-12-18   {{← 7 dicembre}}\n'
             '$ grep -A10 "^CVE-2026-79062$" mediatek-bulletin-2026-12.txt | grep -E "^(High|CWE-|MT)"\n'
             'High\n'
             'CWE-122 [[Heap-based Buffer Overflow]]\n'
             'MT7613, MT7615, MT7629, MT7915, MT7916, MT7981, MT7986, MT7990, MT7992, MT7996'),
        ],
        sources=["Dati: support.keenetic.com,",
                 "corp.mediatek.com. In blu le",
                 "annotazioni, non output."],
    ),
]
