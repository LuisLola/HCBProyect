#!/usr/bin/env python3
"""
Push the official HCB branded Gmail signature to every real user's own
primary "Send mail as" entry (the signature field), using key-less
domain-wide delegation (IAM Credentials API signJwt -> JWT Bearer token
exchange). No service-account key is ever created or downloaded.

Run inside Cloud Shell as accounting@hautecustombeauty.com (has
roles/iam.serviceAccountTokenCreator on the service account below, and
the service account is registered for domain-wide delegation in the
Admin Console with scopes gmail.settings.basic + gmail.settings.sharing).
"""

import json
import time
import base64
import urllib.request
import urllib.error
import google.auth
import google.auth.transport.requests

PROJECT_ID = "sys-95632280212861201067887401"
SERVICE_ACCOUNT_EMAIL = f"hcb-sig-provisioner@{PROJECT_ID}.iam.gserviceaccount.com"
DOMAIN = "hautecustombeauty.com"
GMAIL_SCOPE = "https://www.googleapis.com/auth/gmail.settings.basic https://www.googleapis.com/auth/gmail.settings.sharing"
RESULTS_PATH = "/tmp/hcb_signature_results.json"

LOGO_URL = "https://htmlsigs.s3.amazonaws.com/logos/files/001/380/612/landscape/HCB_LOGO_outlines_OK-1.jpeg"
BANNER_URL = "https://htmlsigs.s3.amazonaws.com/banners/files/000/257/267/medium/Mail_Footer_HD_BOX.PNG"
WEBSITE = "https://www.hautecustombeauty.com"
WEBSITE_LABEL = "www.hautecustombeauty.com"

DISCLAIMER = (
    "This email and any files transmitted with it are confidential and intended solely for the "
    "intended recipient. If you are not the named addressee you should not disseminate, distribute, "
    "copy or alter this email. Any views or opinions presented in this email are solely those of the "
    "author and might not represent those of Haute Custom Beauty. Although Haute Custom Beauty has "
    "taken reasonable precautions to ensure no viruses are present in this email, the company cannot "
    "accept responsibility for any loss or damage arising from the use of this email or attachments. "
    "Please note that your details will be kept securely by Haute Custom Beauty in strict accordance "
    "with the Data Protection Act. We may contact you occasionally regarding activities we are "
    "involved in, which we think may be of interest to you. If, at any time, you wish to change your "
    "details, be removed from certain methods or types of communication, or be removed altogether "
    "from our contacts, please inform us by replying to this email, or to "
    "support@hautecustombeauty.com or phone +34 689 80 70 09 / +1 (737) 615 8434."
)

# email, nombre completo, puesto, pais/region para mostrar, telefono (None si pendiente)
MASTER_DATA = [
    ("gerard@hautecustombeauty.com", "Gerard Subirà Gonzalez", "Co-CEO / COO & Co-Founder", "Global", "+34 638 438 774"),
    ("diego@hautecustombeauty.com", "Diego Méndez Sabre Marroquin", "Co-CEO, Researcher & Product Innovation", "Global", "+34 638 165 329"),
    ("irene@hautecustombeauty.com", "Irene Gonzalez Soley", "Co-Founder & Pro Aesthetician", "USA (Austin)", "+1 737 742 8724"),
    ("gemma@hautecustombeauty.com", "Gemma García Redondo", "Spain Manager", "España", "+34 651 66 69 62"),
    ("inaki.lopez@hautecustombeauty.com", "Iñaki López González", "Marketing Manager", "Global", "+52 55 3903 5422"),
    ("alexandra.cazzilli@hautecustombeauty.com", "Alexandra Cazzilli", "Global Training and Quality Director", "Global", "+34 618 71 71 03"),
    ("kim@hautecustombeauty.com", "Kim Smith", "Formulaciones y Regulatory de producto", "Global", "+34 691 99 66 54"),
    ("innovation@hautecustombeauty.com", "Alejandro Montoya Urrego", "I+D Product Designer", "España / USA", "+34 640 146 825"),
    ("chen@hautecustombeauty.com", "Chen Chuan Ng Her", "Finance & Operations Controller", "España", "+34 618 416 821"),
    ("accounting@hautecustombeauty.com", "Erika Maya Garduño", "Finanzas, Contabilidad y Gestoría", "México y España", "+52 55 5502 9200"),
    ("adminmx@hautecustombeauty.com", "Judith Pérez Vega", "Contabilidad México", "México", "+52 55 5502 9200"),
    ("laura.caneda@hautecustombeauty.com", "Laura Caneda", "Logística y Operaciones Global", "Global", "+34 615 22 07 23"),
    ("operations@hautecustombeauty.com", "Aaron Adán Molina", "Gerente de Apoyo Logístico y Operativo", "España", "+34 627 16 19 94"),
    ("andres.barranco@hautecustombeauty.com", "Andrés Barranco Martinez", "Asistente de Apoyo Logístico y Operativo", "España", "+34 608 63 36 22"),
    ("monica.chichino@hautecustombeauty.com", "Mónica Chichino Acevedo", "Project Lead Graphic Designer", "Global", "+52 55 8567 1572"),
    ("ana@hautecustombeauty.com", "Ana Fernanda Bringas Maya", "RRPP, Dirección y Coordinación de Eventos", "Global", "+52 55 3939 8391"),
    ("abel@hautecustombeauty.com", "Abel Flores Cadenas", "Marketing Digital", "Global", "+52 442 333 1925"),
    ("axa.saavedra@hautecustombeauty.com", "Axa Dariana Saavedra Herrera", "Creadora de Contenido", "Global", "+52 55 3444 6448"),
    ("daniela.baca@hautecustombeauty.com", "Jessica Daniela Baca Arenas", "Marketing", "Global", "+52 55 3933 9432"),
    ("hector@hautecustombeauty.com", "Hector Aguilera Ramos", "Socio HCB México, Representante Legal y Jefe de Tesorería", "México", "+52 55 5403 3122"),
    ("supervisor@hautecustombeauty.com", "Maximiliano Aguilar Montejano", "Gerente de Operaciones", "México", "+52 55 7949 3437"),
    ("angelica@hautecustombeauty.com", "Angélica Medina Pérez", "Supervisora de Operaciones", "México", "+52 56 3670 4332"),
    ("logisticamx@hautecustombeauty.com", "Enrique Solis Burgos", "Asistente de Logística y Operaciones", "México", "+52 55 8003 1719"),
    ("aimme.ventura@hautecustombeauty.com", "Rut Aimme Ventura Rodríguez", "Consultoria de RRHH", "México", "+52 55 6069 7553"),
    ("alejandra@hautecustombeauty.com", "Alejandra Aguilera Labastida", "Socia Haute Custom Beauty México", "México", "+52 55 1048 3161"),
    ("dra.natalia.senderos@hautecustombeauty.com", "Natalia Senderos Brenis", "Doctora", "México", "+52 222 215 3895"),
    ("evelyn.gordillo@hautecustombeauty.com", "Evelyn Yvette Gordillo Soldevilla", "Asistente Dirección", "México", None),
    ("rebeca@hautecustombeauty.com", "Karla Rebeca Abín García", "Skin Coach", "México", "+52 55 7910 4633"),
    ("maritza.ojeda@hautecustombeauty.com", "Maritza Fernanda Ojeda Izquierdo", "Skin Coach", "México", "+52 55 7910 4633"),
    ("consuelo.solano@hautecustombeauty.com", "Consuelo Solano Urbán", "Skin Coach", "México", "+52 55 7910 4633"),
    ("eliana.cortese@hautecustombeauty.com", "Eliana Flavia Cortese", "Skin Coach", "México", "+52 55 7910 4633"),
    ("samanta.camacho@hautecustombeauty.com", "Samanta Camacho Tejeda", "Skin Coach", "México", "+52 55 7910 4633"),
    ("isabel.gutierrez@hautecustombeauty.com", "María Isabel Gutiérrez Ángeles", "Recepción", "México", "+52 55 7910 4633"),
    ("maria.casales@hautecustombeauty.com", "María Eugenia Casales Flores", "Recepción", "México", "+52 55 7910 4633"),
    ("anna@hautecustombeauty.com", "Anna Giuseppina Di Filipo", "Esteticista", "México", "+52 55 7910 4633"),
    ("aida.zafra@hautecustombeauty.com", "Aida Zafra Martínez", "Esteticista", "México", "+52 55 7910 4633"),
    ("noelia@hautecustombeauty.com", "Noelia Herrera Peiro", "Esteticista", "México", "+52 55 7910 4633"),
    ("yuli@hautecustombeauty.com", "Yuliya Pukalo Pukalo", "Esteticista", "México", "+52 55 7910 4633"),
    ("ana.turner@hautecustombeauty.com", "Ana Carolina Turner Batista", "Esteticista", "España y México", "+34 689 80 70 09"),
    ("victoria.sanabria@hautecustombeauty.com", "Victoria Sanabria de Arguello", "Esteticista", "España y México", "+34 689 80 70 09"),
    ("maria.lujan@hautecustombeauty.com", "María Luján Estrada", "Esteticista", "España y México", "+34 689 80 70 09"),
    ("adriana.armesto@hautecustombeauty.com", "Adriana Armesto", "Esteticista", "España y México", "+34 689 80 70 09"),
    ("andrea.sandoval@hautecustombeauty.com", "Laura Andrea Sandoval Hinojosa", "Esteticista", "España y México", "+34 689 80 70 09"),
    ("elizabeth.rodriguez@hautecustombeauty.com", "Elizabeth Rodríguez Martínez", "Auxiliar de Cabina", "México", "+52 55 7910 4633"),
    ("marcela.rodriguez@hautecustombeauty.com", "Marcela Rodríguez Martínez", "Auxiliar de Cabina", "México", "+52 55 7910 4633"),
    ("magdalena.martinez@hautecustombeauty.com", "María Magdalena Martínez Ruiz", "Auxiliar de Cabina", "México", "+52 55 7910 4633"),
    ("shareen.aranda@hautecustombeauty.com", "Shareen Estefani Aranda Galindo", "Auxiliar de Cabina", "México", "+52 55 7910 4633"),
    ("yuliana.hernandez@hautecustombeauty.com", "Yuliana Guadalupe Hernández González", "Auxiliar de Cabina", "México", "+52 55 7910 4633"),
    ("yadira.vazquez@hautecustombeauty.com", "Yadira Yamile Vázquez Vallejo", "Limpieza (SPA Care 1)", "México", None),
    ("spacare2@hautecustombeauty.com", "Elizabeth Salinas Guardado", "Limpieza (SPA Care 2)", "México", None),
    ("spacare3@hautecustombeauty.com", "Jessica Alejandra Alfaro de Jesús", "Limpieza (SPA Care 3)", "México", None),
    ("austin@hautecustombeauty.com", "Kathryne Guerra", "Skin Coach", "USA (Austin)", "+1 737 615 8434"),
    ("austin2@hautecustombeauty.com", "Cindy Butler", "Aesthetician", "USA (Austin)", "+1 737 615 8434"),
]


def build_signature_html(nombre, puesto, pais, telefono):
    contact_line = f"{pais} {telefono}" if telefono else pais
    return f"""<table cellpadding="0" cellspacing="0" border="0" style="border-collapse:collapse;max-width:620px;font-family:Arial,Helvetica,sans-serif;">
  <tr>
    <td style="padding:0 20px 0 0;vertical-align:top;" width="180">
      <img src="{LOGO_URL}" width="156" height="80" alt="Haute Custom Beauty" style="display:block;border:0;">
    </td>
    <td style="vertical-align:middle;">
      <p style="margin:0;font-size:14px;font-weight:bold;color:#000000;">{nombre}</p>
      <p style="margin:2px 0 0 0;font-size:12px;color:#555555;text-transform:uppercase;letter-spacing:0.5px;">{puesto}</p>
      <p style="margin:8px 0 0 0;font-size:12px;color:#000000;">{contact_line}</p>
      <p style="margin:2px 0 0 0;font-size:12px;">
        <a href="{WEBSITE}" target="_blank" style="color:#000000;text-decoration:none;">{WEBSITE_LABEL}</a>
      </p>
    </td>
  </tr>
  <tr>
    <td colspan="2" style="padding-top:16px;">
      <img src="{BANNER_URL}" width="450" height="126" alt="Haute Custom Beauty" style="display:block;border:0;">
    </td>
  </tr>
  <tr>
    <td colspan="2" style="padding-top:12px;">
      <p style="margin:0;font-size:8px;line-height:12px;color:#8a8a8a;">{DISCLAIMER}</p>
    </td>
  </tr>
</table>"""


def _caller_credentials():
    creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
    creds.refresh(google.auth.transport.requests.Request())
    return creds


def get_delegated_access_token(subject_email, scope, caller_creds):
    now = int(time.time())
    claim = {
        "iss": SERVICE_ACCOUNT_EMAIL,
        "sub": subject_email,
        "scope": scope,
        "aud": "https://oauth2.googleapis.com/token",
        "iat": now,
        "exp": now + 3600,
    }
    sign_url = (
        f"https://iamcredentials.googleapis.com/v1/projects/-/serviceAccounts/"
        f"{SERVICE_ACCOUNT_EMAIL}:signJwt"
    )
    body = json.dumps({"payload": json.dumps(claim)}).encode()
    req = urllib.request.Request(
        sign_url,
        data=body,
        method="POST",
        headers={
            "Authorization": f"Bearer {caller_creds.token}",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(req) as resp:
        signed_jwt = json.loads(resp.read())["signedJwt"]

    token_req = urllib.request.Request(
        "https://oauth2.googleapis.com/token",
        data=urllib.parse.urlencode(
            {
                "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
                "assertion": signed_jwt,
            }
        ).encode(),
        method="POST",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    with urllib.request.urlopen(token_req) as resp:
        return json.loads(resp.read())["access_token"]


import urllib.parse  # noqa: E402  (kept near its only use above)


def gmail_api(method, path, access_token, body=None):
    url = f"https://gmail.googleapis.com/gmail/v1/users/me/{path}"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
    })
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read())


def main():
    caller_creds = _caller_credentials()
    results = []

    for email, nombre, puesto, pais, telefono in MASTER_DATA:
        entry = {"email": email, "status": None, "error": None}
        try:
            token = get_delegated_access_token(email, GMAIL_SCOPE, caller_creds)
            send_as_list = gmail_api("GET", "settings/sendAs", token).get("sendAs", [])
            primary = next(
                (s for s in send_as_list if s.get("sendAsEmail", "").lower() == email.lower()),
                None,
            )
            if primary is None:
                entry["status"] = "SKIPPED_NO_SENDAS"
                results.append(entry)
                print(f"[SKIP] {email}: no se encontró su propio sendAs")
                continue

            html = build_signature_html(nombre, puesto, pais, telefono)
            gmail_api(
                "PATCH",
                f"settings/sendAs/{urllib.parse.quote(email)}",
                token,
                {"signature": html},
            )
            entry["status"] = "OK"
            print(f"[OK]   {email}")
        except urllib.error.HTTPError as e:
            entry["status"] = "ERROR"
            entry["error"] = f"HTTP {e.code}: {e.read().decode(errors='replace')[:300]}"
            print(f"[FAIL] {email}: {entry['error']}")
        except Exception as e:  # noqa: BLE001
            entry["status"] = "ERROR"
            entry["error"] = str(e)
            print(f"[FAIL] {email}: {e}")
        results.append(entry)

    with open(RESULTS_PATH, "w") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    ok = sum(1 for r in results if r["status"] == "OK")
    skipped = sum(1 for r in results if r["status"] == "SKIPPED_NO_SENDAS")
    failed = sum(1 for r in results if r["status"] == "ERROR")
    print(f"\nTotal: {len(results)}  OK: {ok}  Skipped: {skipped}  Failed: {failed}")
    print(f"Resultados guardados en {RESULTS_PATH}")


if __name__ == "__main__":
    main()
