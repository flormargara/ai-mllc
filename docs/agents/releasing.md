# Releasing

Runbook para cortar un release de MLLC. Lo ejecuta un agente en la raíz del repositorio propio, con un mantenedor que confirma en los puntos de parada. Ejecutalo solo cuando el mantenedor pida un release; leerlo para editarlo no lo activa (ver `docs/agents/agent-artifacts.md`).

Un release es: una versión nueva en los cinco `pyproject.toml`, una sección nueva en `CHANGELOG.md`, ambas en `main` por PR, y un tag `vX.Y.Z[aN|bN|rcN]` pusheado sobre ese merge. El push del tag dispara `.github/workflows/release.yml`, que verifica, testea y crea el GitHub Release con la sección del changelog como cuerpo. Tag y versión son el mismo texto con prefijo `v` (`0.1.0a1` → `v0.1.0a1`); las versiones con `a`, `b` o `rc` salen marcadas *pre-release*.

## Puntos de parada

Detenete y pedí confirmación explícita del mantenedor, con el comando exacto que vas a ejecutar, antes de:

- **S1, push del tag.** El push publica el tag y arranca el workflow que crea el Release: pedí una sola confirmación que nombre ambos efectos.
- **S2, crear un Release por fuera del workflow** (`gh release create` manual). No es parte del camino normal.
- **S3, cambiar la configuración del repositorio** (branch protection, rulesets, secrets, settings). Un release no la necesita; si falta algo, informalo.

Una respuesta ambigua o ausente es "no". Entre paradas seguí sin preguntar.

## Convenciones

Todos los comandos corren desde la raíz del repositorio propio. Cada llamada de shell nueva necesita las variables y la función de abajo; redefinilas (el estado no persiste entre llamadas). `<VERSION>` es la versión PEP 440 sin prefijo, por ejemplo `0.1.0a2`.

```
ROOT=$(git rev-parse --show-toplevel)
REPO=$(git -C "$ROOT" remote get-url origin | sed -E 's#^(https://github.com/|git@github.com:)##; s#\.git$##')
VERSION=<VERSION>
TAG=v$VERSION
gh_git() { git -c credential.helper='!f(){ echo username=x-access-token; echo "password=$(gh auth token)"; };f' "$@"; }
```

`gh_git` empuja y trae por HTTPS con el token de `gh`, sin tocar la configuración de git (mecanismo y motivo en `docs/agents/issue-tracker.md`). Usá `gh_git` para todo acceso de red de `git` y salteá `git push` contra un `origin` SSH. `$REPO` es el único destino: todo comando `gh` lo lleva en `--repo "$REPO"`.

## Paso 0: precondiciones

Hecho cuando los seis chequeos pasan; si uno falla, detenete e informá cuál.

1. Repositorio destino: `echo "$REPO"` imprime `owner/repository` y no contiene `pr-coe-genai-spec-kitti`. El directorio es la raíz propia: `git -C "$ROOT" rev-parse --show-toplevel` no apunta a `pr-coe-genai-spec-kitti/`.
2. Autenticación y destino verificado:
   ```
   gh auth status
   gh repo view "$REPO" --json nameWithOwner,viewerPermission --jq '.nameWithOwner + " " + .viewerPermission'
   ```
   Hecho: `gh auth status` termina en 0, el `nameWithOwner` es igual a `$REPO` y el permiso es `WRITE`, `MAINTAIN` o `ADMIN`.
3. Rama y árbol: `git branch --show-current` imprime `main` y `git status --porcelain` no imprime nada.
4. `main` actualizada:
   ```
   gh_git fetch "https://github.com/$REPO.git" main
   test "$(git rev-parse HEAD)" = "$(git rev-parse FETCH_HEAD)" && echo up-to-date
   ```
   Hecho: imprime `up-to-date`. Si no, `git merge --ff-only FETCH_HEAD` y repetí.
5. CI verde sobre `main`: el último run de cada workflow de tests terminó en éxito.
   ```
   gh run list --repo "$REPO" --branch main --limit 30 --json workflowName,conclusion,status,createdAt \
     --jq 'group_by(.workflowName) | map(sort_by(.createdAt) | last) | .[] | "\(.workflowName)\t\(.status)\t\(.conclusion)"'
   ```
   Hecho: todas las filas dicen `completed	success`. Los workflows filtran por paths, así que el último run de cada uno puede ser de un commit anterior al `HEAD`; es lo esperado.
6. Tag libre y versión nueva:
   ```
   python3 scripts/release/versioning.py check
   git tag --list 'v*' --sort=-v:refname | head -3
   gh_git ls-remote --tags "https://github.com/$REPO.git" "refs/tags/$TAG"
   ```
   Hecho: `check` imprime `All 5 packages declare <vigente>` (si falla, los `pyproject` ya divergen: informá y detenete), `$VERSION` es posterior al último tag listado en la secuencia `a` → `b` → `rc` → estable, y `ls-remote` no imprime nada. Sin tags previos, `$VERSION` es el primer release y la versión vigente de los `pyproject` no es referencia de orden. Un tag existente se salta: usá la versión siguiente.

Compuerta del mantenedor: preguntale si hizo el smoke manual del recorrido del tester (bootstrap, `/mllc-intake`, cierre con decisión, reporte con `/mllc-issue`) en Kiro y en Cursor sobre el `HEAD` de `main`, y qué versión quiere. Hecho: respuesta afirmativa explícita y `$VERSION` fijada. Sin ella, no sigas.

## Paso 1: rama de release

```
git switch -c "release/$TAG"
```

Hecho: `git branch --show-current` imprime `release/$TAG`.

## Paso 2: subir la versión

```
python3 scripts/release/versioning.py bump "$VERSION"
python3 scripts/release/versioning.py check
```

Hecho: el `bump` imprime `All 5 packages set to $VERSION`, el `check` imprime `All 5 packages declare $VERSION`, y `git status --porcelain` lista exactamente cinco `pyproject.toml` modificados (`core`, `adapters/{kiro,cursor,copilot}/wrapper`, `ui`). Una versión inválida hace fallar el `bump` sin escribir nada.

## Paso 3: changelog

Si `CHANGELOG.md` ya tiene una sección `## $VERSION`, revisala y completala; si no, agregala encima de la sección de la versión anterior, siguiendo la plantilla del comentario del archivo. Incluí solo las subsecciones con contenido y siempre `### Qué probar`: qué recorrido hacer con esta versión y qué observar. Escribí `### BREAKING` con la instrucción de migración o de reinicio de la iniciativa si cambió algo de `.mllc/` (solo con cambio de minor). Armá `Agregado`, `Cambiado` y `Corregido` desde los tickets y PRs mergeados desde el tag anterior: `git log --merges --oneline "$(git describe --tags --abbrev=0 2>/dev/null || git rev-list --max-parents=0 HEAD)"..HEAD`.

Comprobá el resultado con la misma extracción que usa el workflow:

```
python3 scripts/release/release_notes.py --tag "$TAG" --notes-file /tmp/notes-$TAG.md
grep -q '^### Qué probar' /tmp/notes-$TAG.md && echo has-que-probar
```

Hecho: el script imprime `prerelease=true` si la versión lleva `a`, `b` o `rc` y `prerelease=false` si no, coincide con lo que querés publicar, y la segunda línea imprime `has-que-probar`. Leé `/tmp/notes-$TAG.md` completo: es el cuerpo exacto del Release. El script falla si no hay sección de esa versión o si está vacía; no verifica que `Qué probar` exista, por eso el `grep`.

## Paso 4: PR de release

```
git add CHANGELOG.md core/pyproject.toml adapters/kiro/wrapper/pyproject.toml adapters/cursor/wrapper/pyproject.toml adapters/copilot/wrapper/pyproject.toml ui/pyproject.toml
git commit -m "chore(release): $TAG"
gh_git push "https://github.com/$REPO.git" "release/$TAG"
gh pr create --repo "$REPO" --base main --head "release/$TAG" --title "chore(release): $TAG" --body-file /tmp/notes-$TAG.md
```

Hecho: `gh pr create` imprime la URL del PR; guardá el número como `PR`. El commit contiene solo esos seis archivos (`git show --stat HEAD`).

Esperá los checks:

```
gh pr checks "$PR" --repo "$REPO" --watch
```

Hecho: termina en 0 con todos los checks en `pass`. El PR toca `core/**`, así que corren los cuatro workflows de tests más `version consistency`. Si falla uno, no mergees: arreglalo en la misma rama (nuevo commit), o informá al mantenedor si el fallo no es del release.

## Paso 5: merge del PR

Pedí al mantenedor que apruebe el PR si la protección de `main` exige revisión; no cambies esa configuración (S3). Con checks verdes y la aprobación:

```
gh pr merge "$PR" --repo "$REPO" --merge
gh pr view "$PR" --repo "$REPO" --json state,mergeCommit --jq '.state + " " + .mergeCommit.oid'
```

Hecho: imprime `MERGED <sha>`. Luego, sobre `main`:

```
git switch main
gh_git fetch "https://github.com/$REPO.git" main
git merge --ff-only FETCH_HEAD
python3 scripts/release/versioning.py check --tag "$TAG"
```

Hecho: `git rev-parse HEAD` es igual a `<sha>` del merge, el árbol está limpio y `check --tag` imprime `All 5 packages declare $VERSION`. Estos son los mismos controles que corre el job `verify` del workflow.

## Paso 6: tag (S1)

Creá el tag local, anotado, sobre el merge:

```
git tag -a "$TAG" -m "$TAG"
git rev-parse "$TAG^{commit}"
```

Hecho: el segundo comando imprime el mismo `<sha>` del merge.

**S1.** Mostrale al mantenedor `$TAG`, `<sha>`, la versión, el valor de `prerelease` del paso 3 y el comando de abajo; decí que el push publica el tag e inicia la creación del Release `$TAG` en `$REPO`. Con confirmación explícita:

```
gh_git push "https://github.com/$REPO.git" "refs/tags/$TAG"
gh_git ls-remote --tags "https://github.com/$REPO.git" "refs/tags/$TAG"
```

Hecho: `ls-remote` imprime el tag. Empujá solo ese tag, nunca `--tags` ni `--force`.

## Paso 7: verificar el Release

```
gh run list --repo "$REPO" --workflow release.yml --branch "$TAG" --limit 1 --json databaseId,status,conclusion
gh run watch "$RUN_ID" --repo "$REPO" --exit-status
gh release view "$TAG" --repo "$REPO" --json tagName,isPrerelease,url,body
```

`$RUN_ID` es el `databaseId` del primer comando; si la lista sale vacía, esperá unos segundos y repetí. Hecho: `gh run watch` termina en 0 (los seis jobs `release: …`, de `release: verify tag and changelog` a `release: publish`, en éxito; el primero también rechaza un tag cuyo commit no está en `main`), `tagName` es `$TAG`, `isPrerelease` coincide con el `prerelease` del paso 3 y `body` es el contenido de `/tmp/notes-$TAG.md` (sin diferencias salvo espacios finales). Informá la `url` al mantenedor. Después, el smoke de actualización queda a cargo del mantenedor: `git -C <checkout> fetch --tags && git -C <checkout> checkout $TAG` y, desde la raíz de un proyecto de prueba, `bash <checkout>/adapters/<harness>/bootstrap.sh` (`<harness>` es `kiro` o `cursor`).

## Si el workflow falla

Un tag publicado no se reescribe: no lo muevas, no lo borres y no hagas push forzado. El camino es siempre hacia adelante.

1. Identificá el job que falló: `gh run view "$RUN_ID" --repo "$REPO" --log-failed`.
2. Si el fallo es de infraestructura (runner, red, instalación de dependencias) y el código del tag no tiene la culpa, reintentá una vez: `gh run rerun "$RUN_ID" --repo "$REPO" --failed`. Es el mismo tag y el mismo código; no requiere nueva confirmación porque S1 ya la cubrió.
3. Si el fallo es del contenido (tag sobre un commit que no está en `main`, versiones que no coinciden con el tag, changelog sin sección, tests rojos): el tag queda sin Release. Corregí en `main` por un PR nuevo y cortá el release con la versión siguiente (`a2` después de `a1`), repitiendo desde el paso 0. Nunca reutilices el número fallido. Mencioná el tag fallido en `### Corregido` de la sección nueva si afecta a quien lo haya consumido.
4. Si el workflow terminó bien pero el Release es incorrecto (notas, flag de pre-release), informá al mantenedor y proponé `gh release edit "$TAG" --repo "$REPO" ...` o el release siguiente; ejecutá el comando solo con su confirmación (S2).
5. Crear el Release a mano para un tag cuyo workflow falló requiere S2 y salta las verificaciones: proponé en su lugar el release siguiente.

Terminá informando: tag, resultado del workflow, URL del Release o motivo del fallo y próximo paso.

## Referencia: branch protection esperada en `main`

Solo describe qué verificar; no la apliques (S3). Configuración esperada:

- PR obligatorio para entrar a `main`; sin push directo.
- Checks requeridos, con el nombre exacto del contexto: `mllc-core tests`, `mllc-kiro adapter tests`, `mllc-cursor adapter tests`, `mllc-ui tests` y `version consistency`. `mllc-copilot adapter tests` corre en cada PR pero queda fuera de los requeridos mientras Copilot esté deprecado, aunque su `pyproject` se versione igual.

Para consultarla (solo lectura; `gh api` no acepta `--repo`, el repositorio va explícito en la ruta):

```
gh api "repos/$REPO/branches/main/protection" --jq '{pr: .required_pull_request_reviews, checks: .required_status_checks.contexts}'
```

Un `404 Branch not protected` significa que no está aplicada. Reportá la diferencia con lo esperado y no la corrijas.

Cada uno de esos workflows corre en todo PR, sin filtro de paths, y su job lleva ese nombre único; los jobs de `release.yml` llevan el prefijo `release:` y no cuentan como checks de PR. Si un contexto difiere, el nombre real se lee en `gh pr checks <PR> --repo "$REPO"`.
