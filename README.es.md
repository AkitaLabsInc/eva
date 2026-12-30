<p align="center">
  <a href="assets/eva-logo.png"><img src="apps/desktop/public/eva.png" alt="Eva" width="160" height="160"></a>
</p>

<h1 align="center">Eva</h1>

<p align="center"><a href="https://sh4un-dot-com.github.io/hermes-agent/">Conoce a Eva</a></p>

<p align="center">
  <strong>Agente autohospedado para Linux, FreeBSD y NetBSD</strong>
</p>

<p align="center" dir="ltr"><a href="README.md">English</a> · <strong>Español</strong> · <a href="README.zh-CN.md">简体中文</a> · <a href="README.ur-pk.md">اردو</a></p>

Eva ejecuta comandos, administra archivos y programa tareas en tu equipo. Puedes usar el mismo perfil en la terminal, el panel web, la aplicación de escritorio y la pasarela de mensajería.

El asistente de configuración ofrece primero **OpenRouter** y después **Ollama local**. OpenRouter envía las solicitudes del modelo fuera del equipo. Con Ollama, la inferencia se ejecuta en el propio equipo.

Busca extensiones por título o identificador en **Eva Market → Plugins**. Revisa el autor, el código de origen y la versión antes de instalar.

## Novedades

- **[Voz](apps/docs/content/en/user-guide/features/voice-mode.md#desktop-voice-on-a-slow-connection)**. Eva ajusta la reproducción cuando los paquetes se retrasan. Las pasarelas remotas compatibles pueden usar Opus. Cada perfil guarda sus propias grabaciones.
- **[Escritorio remoto](apps/docs/content/en/user-guide/desktop.md#bot-screen-on-a-slow-connection)**. El visor ajusta la calidad de imagen durante las llamadas y admite H.264 cuando ambos extremos lo permiten.
- **[Transferencias](apps/docs/content/en/user-guide/desktop.md#downloading-large-files-and-backups)**. La aplicación nativa puede reintentar solo la parte interrumpida de una descarga. Las copias de seguridad entre pasarelas compatibles admiten verificación por bloques y compresión Zstandard.
- **FreeBSD y NetBSD**. Cada perfil puede tener su propio servicio `rc.d`. Su propietario puede consultar el estado. En BSD, `eva desktop` abre el espacio de trabajo en el navegador.

## Instalación

**Conserva tus perfiles** Antes de reemplazar una instalación, detén la pasarela y haz una copia de seguridad. Conserva el directorio de datos existente. Consulta la [guía de migración](apps/docs/content/en/getting-started/migrate-from-hermes.md).

En FreeBSD y NetBSD, sigue la [guía de instalación nativa](apps/docs/content/en/getting-started/installation.md#freebsd-and-netbsd). Incluye los paquetes necesarios, el arranque con `rc.d` y la interfaz portátil.

En Linux, macOS o WSL2, instala Git, Bash y curl. Desde la raíz de este repositorio, ejecuta los siguientes comandos para conservar la rama actual.

```sh
(
  set -e
  for stage in prerequisites venv python-deps config products complete; do
    bash scripts/install.sh --dir "$PWD" --stage "$stage"
  done
)
export PATH="$HOME/.local/bin:$PATH"
```

## Primeros pasos

Usa `eva setup` para configurar el perfil y `eva` para conversar. Elige el proveedor con `eva model`. Para conectar una plataforma de mensajería, ejecuta `eva gateway setup`.

```sh
eva --tui
eva dashboard
eva desktop
eva doctor
```

En un equipo dedicado, [configura la cuenta de servicio](apps/docs/content/en/getting-started/installation.md#administer-a-linux-freebsd-or-netbsd-host) antes de habilitar el arranque automático. Eva hereda los permisos de esa cuenta. Si se ejecuta como root, puede modificar todo el sistema.

Los comandos anteriores siguen disponibles para los scripts existentes.

[Documentación](apps/docs/content/en/index.mdx) · [Referencia de comandos](apps/docs/content/en/reference/cli-commands.md) · [Licencia MIT](LICENSE)
