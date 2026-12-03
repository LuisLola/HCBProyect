#!/usr/bin/env python3
"""
Aprovisiona, para todos los miembros (usuarios reales) de los 10 grupos de
HCB, un alias "Send mail as" (sendAs) ya verificado hacia la direccion del
grupo correspondiente, usando domain-wide delegation (sin API key estatica:
la cuenta de servicio se "impersona" firmando JWTs con la API de IAM
Credentials, usando el rol Service Account Token Creator que ya tiene
accounting@hautecustombeauty.com sobre esta service account).

Requiere, ya configurado antes de ejecutar:
  - Service account: hcb-groups-sendas-provisioner@<project>.iam.gserviceaccount.com
  - Domain-wide delegation para su Client ID con los scopes:
      https://www.googleapis.com/auth/gmail.settings.sharing
      https://www.googleapis.com/auth/admin.directory.group.readonly
      https://www.googleapis.com/auth/admin.directory.group.member.readonly
      https://www.googleapis.com/auth/admin.directory.user.readonly
  - gcloud autenticado como un super admin del dominio (se usa como "sub"
    para las llamadas de lectura al Directory API).

Ejecutar dentro de Cloud Shell (ya autenticado via navegador, sin exportar
ninguna key), con las libs necesarias instaladas (ver bootstrap abajo).
"""

import datetime
import json
import subprocess
import sys
import time

import google.auth
import requests

# ---------------------------------------------------------------------------
# Configuracion
# ---------------------------------------------------------------------------

SERVICE_ACCOUNT_EMAIL = "hcb-groups-sendas-provisioner@sys-95632280212861201067887401.iam.gserviceaccount.com"

# Super admin del dominio usado para leer el Directory (listar miembros).
# Debe ser una cuenta con privilegios de administrador en Workspace.
ADMIN_IMPERSONATE = "accounting@hautecustombeauty.com"

DOMAIN = "hautecustombeauty.com"

GROUPS = [
    "admin@hautecustombeauty.com",
    "administracionmx@hautecustombeauty.com",
    "buyer@hautecustombeauty.com",
    "citas@hautecustombeauty.com",
    "jobs@hautecustombeauty.com",
    "orders@hautecustombeauty.com",
    "partnerships@hautecustombeauty.com",
    "soporte@hautecustombeauty.com",
    "spa@hautecustombeauty.com",
    "support@hautecustombeauty.com",
]

GMAIL_SCOPE = "https://www.googleapis.com/auth/gmail.settings.sharing"
DIRECTORY_SCOPES = (
    "https://www.googleapis.com/auth/admin.directory.group.readonly "
    "https://www.googleapis.com/auth/admin.directory.group.member.readonly "
    "https://www.googleapis.com/auth/admin.directory.user.readonly"
)

TOKEN_URL = "https://oauth2.googleapis.com/token"
IAMCREDENTIALS_SIGNJWT_URL = (
    "https://iamcredentials.googleapis.com/v1/projects/-/serviceAccounts/"
    f"{SERVICE_ACCOUNT_EMAIL}:signJwt"
)

RESULTS_LOG = "/tmp/hcb_sendas_results.json"


# ---------------------------------------------------------------------------
# Autenticacion: self-signed JWT firmado remotamente via IAM Credentials API
# (signJwt) e intercambiado por un access token "sub=<usuario>" (domain-wide
# delegation). No se descarga ni se ve nunca la clave privada del SA.
# ---------------------------------------------------------------------------


def _caller_credentials():
    """Credenciales del usuario actualmente autenticado en gcloud (accounting@),
    usadas solo para poder llamar a signJwt (gracias al rol Service Account
    Token Creator que ya tiene concedido sobre el SA)."""
    creds, _ = google.auth.default(
        scopes=["https://www.googleapis.com/auth/cloud-platform"]
    )
    if not creds.valid:
        creds.refresh(google.auth.transport.requests.Request())
    return creds


def get_delegated_access_token(subject_email: str, scope: str, caller_creds) -> str:
    """Obtiene un access token que actua 'como' subject_email, para el scope
    dado, firmando el JWT de domain-wide delegation via signJwt (sin key
    local) y canjeandolo en el token endpoint."""
    now = int(time.time())
    claims = {
        "iss": SERVICE_ACCOUNT_EMAIL,
        "scope": scope,
        "aud": TOKEN_URL,
        "exp": now + 3600,
        "iat": now,
        "sub": subject_email,
    }

    resp = requests.post(
        IAMCREDENTIALS_SIGNJWT_URL,
        headers={
            "Authorization": f"Bearer {caller_creds.token}",
            "Content-Type": "application/json",
        },
        data=json.dumps({"payload": json.dumps(claims)}),
        timeout=30,
    )
    resp.raise_for_status()
    signed_jwt = resp.json()["signedJwt"]

    token_resp = requests.post(
        TOKEN_URL,
        data={
            "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
            "assertion": signed_jwt,
        },
        timeout=30,
    )
    if token_resp.status_code != 200:
        raise RuntimeError(
            f"Token exchange fallo para sub={subject_email} scope={scope}: "
            f"{token_resp.status_code} {token_resp.text}"
        )
    return token_resp.json()["access_token"]


# ---------------------------------------------------------------------------
# Directory API: enumerar miembros reales (usuarios) de cada grupo
# ---------------------------------------------------------------------------


def list_group_members(group_email: str, directory_token: str):
    members = []
    page_token = None
    while True:
        url = (
            "https://admin.googleapis.com/admin/directory/v1/groups/"
            f"{group_email}/members"
        )
        params = {"maxResults": 200}
        if page_token:
            params["pageToken"] = page_token
        r = requests.get(
            url,
            headers={"Authorization": f"Bearer {directory_token}"},
            params=params,
            timeout=30,
        )
        if r.status_code == 404:
            print(f"  [!] Grupo no encontrado: {group_email}")
            return []
        r.raise_for_status()
        data = r.json()
        for m in data.get("members", []):
            # Solo usuarios reales con bandeja Gmail; se excluyen miembros
            # que sean a su vez otros grupos (type == GROUP) o externos.
            if m.get("type") == "USER" and m.get("email", "").endswith(
                f"@{DOMAIN}"
            ):
                members.append(m["email"])
        page_token = data.get("nextPageToken")
        if not page_token:
            break
    return members


# ---------------------------------------------------------------------------
# Gmail API: crear el sendAs alias (pre-verificado, treatAsAlias=True)
# ---------------------------------------------------------------------------


def create_sendas_alias(user_email: str, group_email: str, display_name: str, caller_creds):
    token = get_delegated_access_token(user_email, GMAIL_SCOPE, caller_creds)
    url = f"https://gmail.googleapis.com/gmail/v1/users/{user_email}/settings/sendAs"
    body = {
        "sendAsEmail": group_email,
        "displayName": display_name,
        "treatAsAlias": True,
    }
    r = requests.post(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        data=json.dumps(body),
        timeout=30,
    )
    return r.status_code, r.text


def main():
    caller_creds = _caller_credentials()

    print(f"Obteniendo token de Directory (impersonando a {ADMIN_IMPERSONATE})...")
    directory_token = get_delegated_access_token(
        ADMIN_IMPERSONATE, DIRECTORY_SCOPES, caller_creds
    )

    results = []
    for group in GROUPS:
        group_local = group.split("@")[0]
        display_name = f"{group_local.capitalize()} - Haute Custom Beauty"
        print(f"\n=== Grupo: {group} ===")
        members = list_group_members(group, directory_token)
        print(f"  Miembros (usuarios reales): {len(members)}")
        for member in members:
            # No tiene sentido que el propio grupo se auto-asigne su alias
            if member == group:
                continue
            try:
                status, body = create_sendas_alias(
                    member, group, display_name, caller_creds
                )
                ok = status in (200, 409)  # 409 = ya existe, lo consideramos OK
                print(f"    - {member}: HTTP {status}" + ("" if ok else f" -> {body[:200]}"))
                results.append(
                    {
                        "member": member,
                        "group": group,
                        "status": status,
                        "ok": ok,
                        "ts": datetime.datetime.utcnow().isoformat(),
                    }
                )
            except Exception as e:  # noqa: BLE001
                print(f"    - {member}: ERROR {e}")
                results.append(
                    {
                        "member": member,
                        "group": group,
                        "status": None,
                        "ok": False,
                        "error": str(e),
                        "ts": datetime.datetime.utcnow().isoformat(),
                    }
                )

    with open(RESULTS_LOG, "w") as f:
        json.dump(results, f, indent=2)

    total = len(results)
    ok_count = sum(1 for r in results if r["ok"])
    print(f"\n=== RESUMEN: {ok_count}/{total} aliases OK. Log: {RESULTS_LOG} ===")


if __name__ == "__main__":
    main()
