<p align="center">
  <a href="assets/eva-logo.png"><img src="apps/desktop/public/eva.png" alt="Eva" width="160" height="160"></a>
</p>

<h1 align="center">Eva</h1>

<p align="center"><a href="https://akitalabsinc.github.io/eva/">Conoce a Eva</a></p>

<p align="center">
  <strong>Agente autohospedado para Linux, FreeBSD y NetBSD</strong>
</p>

<p align="center" dir="ltr"><a href="README.md">English</a> · <strong>Español</strong> · <a href="README.zh-CN.md">简体中文</a> · <a href="README.ur-pk.md">اردو</a></p>

Eva ejecuta comandos, administra archivos y programa tareas en tu equipo. Puedes usar el mismo perfil en la terminal, la aplicación web, la aplicación de escritorio y la pasarela de mensajería.

El asistente de configuración ofrece primero **OpenRouter** y después **Ollama local**. OpenRouter envía las solicitudes del modelo fuera del equipo. Con Ollama, la inferencia se ejecuta en el propio equipo.

Busca extensiones por título o identificador en **Eva Market → Plugins**. Revisa el autor, el código de origen y la versión antes de instalar.

## Novedades

- **[Supervisión del equipo](apps/docs/content/en/reference/cli-commands.md#eva-host)**. `eva host` muestra los procesos que más recursos consumen, los registros recientes y los cambios detectados. `eva host monitor` guarda una muestra. En un equipo con EvaOS, `eva host check` comprueba los servicios y `eva host history` muestra lo que ocurrió entre sesiones.
- **[Eva Swarm](apps/docs/content/en/user-guide/messaging/a2a.md)**. Conecta agentes de distintos equipos mediante A2A. Consulta su disponibilidad con `eva a2a status`, asigna tareas según sus capacidades y reanuda un plan sin repetir los pasos terminados.
- **[Voz](apps/docs/content/en/user-guide/features/voice-mode.md#desktop-voice-on-a-slow-connection)**. Eva ajusta la reproducción cuando los paquetes se retrasan. Las pasarelas remotas compatibles pueden usar Opus. Cada perfil guarda sus propias grabaciones.
- **[Escritorio remoto](apps/docs/content/en/user-guide/desktop.md#bot-screen-on-a-slow-connection)**. El visor ajusta la calidad de imagen durante las llamadas y admite H.264 cuando ambos extremos lo permiten.
- **[Transferencias](apps/docs/content/en/user-guide/desktop.md#downloading-large-files-and-backups)**. La aplicación nativa puede reintentar solo la parte interrumpida de una descarga. Las copias de seguridad entre pasarelas compatibles admiten verificación por bloques y compresión Zstandard.
- **FreeBSD y NetBSD**. Cada perfil puede tener su propio servicio `rc.d`. Su propietario puede consultar el estado. En BSD, `eva desktop` abre el espacio de trabajo en el navegador.

## Instalación

**Conserva tus perfiles** Antes de reemplazar una instalación, detén la pasarela y haz una copia de seguridad. Conserva el directorio de datos existente. Consulta la [guía de migración](apps/docs/content/en/getting-started/migrate-from-hermes.md).

- **Servidor remoto**. [Revisa la instalación por SSH](apps/docs/content/en/getting-started/installation.md#remote-vps-over-ssh) desde tu equipo. `scripts/vps_install.sh --dry-run usuario@servidor` se conecta para comprobar los requisitos sin instalar nada.
- **EvaOS**. [Instala NetBSD desde una memoria USB](apps/docs/content/en/guides/evaos.md#install-from-a-usb-drive) y [configura EvaOS en el equipo](apps/docs/content/en/guides/evaos.md#provision-an-installed-netbsd-host). Si NetBSD ya está instalado, puedes conectarte como root por SSH y usar `--evaos`.
- **FreeBSD, NetBSD y Adamantium**. La [guía de instalación nativa](apps/docs/content/en/getting-started/installation.md#freebsd-and-netbsd) incluye los paquetes necesarios, el arranque con `rc.d` y la interfaz portátil.

En Linux, macOS o WSL2, instala Git, Bash y curl. Si aún no tienes el código, ejecuta `git clone https://github.com/AkitaLabsInc/eva.git` y `cd eva`. Desde la raíz del repositorio, instala la rama actual.

```sh
(
  set -e
  for stage in prerequisites venv python-deps config products complete; do
    bash scripts/install.sh --dir "$PWD" --stage "$stage"
  done
)
export PATH="$HOME/.local/bin:$PATH"
eva --version
```

## Primeros pasos

Usa `eva setup` para configurar el perfil y `eva` para conversar. Elige el proveedor con `eva model`. Para conectar una plataforma de mensajería, ejecuta `eva gateway setup`.

```sh
eva --tui
eva webapp
eva desktop
eva doctor
```

En un equipo dedicado, [configura la cuenta de servicio](apps/docs/content/en/getting-started/installation.md#administer-a-linux-freebsd-or-netbsd-host) antes de habilitar el arranque automático. Eva hereda los permisos de esa cuenta. Si se ejecuta como root, puede modificar todo el sistema.

`eva webapp` abre el espacio de trabajo en el navegador. El antiguo panel `eva dashboard` sigue disponible para los scripts existentes.

[Documentación](apps/docs/content/en/index.mdx) · [Referencia de comandos](apps/docs/content/en/reference/cli-commands.md) · [Licencia MIT](LICENSE)
