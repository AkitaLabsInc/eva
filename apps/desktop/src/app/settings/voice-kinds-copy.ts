import { useI18n } from '@/i18n'
import { redesignCopy } from '@/i18n/redesign-copy'
import type { BundledLocale } from '@/i18n/types'

/**
 * The two kinds of voice call, named the same on every surface that picks or reports one:
 * live voice (one realtime model, needs the user's own sign-in or key) and Voice Chat (the
 * agent answers, speech-to-text and text-to-speech carry it). Engine names stay brand names.
 */
const en = {
  autoOption: 'Auto: live when ready',
  chatOption: 'Voice Chat (not live)',
  callLive: (engine: string) => `The call button starts live voice with ${engine}.`,
  callChat: 'The call button starts Voice Chat (not live).',
  callNotReady: (engine: string) => `The call button is set to ${engine}, which is not ready yet, so calls use Voice Chat.`,
  howToLive: 'No live voice is set up yet. Connect a provider below or keep using Voice Chat.',
  ready: 'Ready',
  notReady: 'Not set up',
  needsSignInOrKey: (account: string, vendor: string) => `Needs: ${account} sign-in or ${vendor} API key`,
  needsKey: (vendor: string) => `Needs: ${vendor} API key`,
  menuLive: (engine: string) => `Calls use live voice (${engine})`,
  menuChat: 'Calls use Voice Chat (not live)',
  menuLiveHint: 'Live voice requires a supported sign-in or API key.'
}

type VoiceKindsCopy = typeof en

const copy = {
  en,
  fr: {
    autoOption: 'Auto : direct si prêt',
    chatOption: 'Voice Chat (pas en direct)',
    callLive: engine => `Le bouton d’appel lance la voix en direct avec ${engine}.`,
    callChat: 'Le bouton d’appel lance Voice Chat (pas en direct).',
    callNotReady: engine => `Le bouton d’appel est réglé sur ${engine}, qui n’est pas encore prêt : les appels utilisent donc Voice Chat.`,
    howToLive: 'Aucune voix en direct n’est configurée. Connectez un fournisseur ci-dessous ou gardez la discussion vocale.',
    ready: 'Prêt',
    notReady: 'Pas configuré',
    needsSignInOrKey: (account, vendor) => `Nécessite une connexion ${account} ou une clé API ${vendor}`,
    needsKey: vendor => `Nécessite une clé API ${vendor}`,
    menuLive: engine => `Les appels utilisent la voix en direct (${engine})`,
    menuChat: 'Les appels utilisent Voice Chat (pas en direct)',
    menuLiveHint: 'La voix en direct nécessite un compte compatible ou une clé API.'
  },
  de: {
    autoOption: 'Auto: live, wenn bereit',
    chatOption: 'Voice Chat (nicht live)',
    callLive: engine => `Der Anruf-Button startet die Live-Stimme mit ${engine}.`,
    callChat: 'Der Anruf-Button startet Voice Chat (nicht live).',
    callNotReady: engine => `Der Anruf-Button ist auf ${engine} gestellt, das noch nicht bereit ist, daher nutzen Anrufe Voice Chat.`,
    howToLive: 'Noch keine Live-Stimme eingerichtet. Verbinde unten einen Anbieter oder nutze den Sprachchat.',
    ready: 'Bereit',
    notReady: 'Nicht eingerichtet',
    needsSignInOrKey: (account, vendor) => `Braucht eine ${account}-Anmeldung oder einen ${vendor}-API-Schlüssel`,
    needsKey: vendor => `Braucht einen ${vendor}-API-Schlüssel`,
    menuLive: engine => `Anrufe nutzen die Live-Stimme (${engine})`,
    menuChat: 'Anrufe nutzen Voice Chat (nicht live)',
    menuLiveHint: 'Live-Sprache erfordert eine unterstützte Anmeldung oder einen API-Schlüssel.'
  },
  es: {
    autoOption: 'Auto: en vivo si está lista',
    chatOption: 'Voice Chat (no en vivo)',
    callLive: engine => `El botón de llamada inicia la voz en vivo con ${engine}.`,
    callChat: 'El botón de llamada inicia Voice Chat (no en vivo).',
    callNotReady: engine => `El botón de llamada está configurado en ${engine}, que aún no está listo, así que las llamadas usan Voice Chat.`,
    howToLive: 'No hay voz en directo configurada. Conecta un proveedor o sigue usando el chat de voz.',
    ready: 'Listo',
    notReady: 'Sin configurar',
    needsSignInOrKey: (account, vendor) => `Necesita iniciar sesión con ${account} o una clave API de ${vendor}`,
    needsKey: vendor => `Necesita una clave API de ${vendor}`,
    menuLive: engine => `Las llamadas usan voz en vivo (${engine})`,
    menuChat: 'Las llamadas usan Voice Chat (no en vivo)',
    menuLiveHint: 'La voz en directo requiere una cuenta compatible o una clave API.'
  },
  ja: {
    autoOption: '自動：準備できたらライブ',
    chatOption: 'Voice Chat（ライブではない）',
    callLive: engine => `通話ボタンは ${engine} のライブ音声を開始します。`,
    callChat: '通話ボタンは Voice Chat（ライブではない）を開始します。',
    callNotReady: engine => `通話ボタンは ${engine} に設定されていますが、まだ準備ができていないため、通話は Voice Chat を使います。`,
    howToLive: 'ライブ音声は未設定です。下でプロバイダーに接続するか、音声チャットを続けてください。',
    ready: '準備完了',
    notReady: '未設定',
    needsSignInOrKey: (account, vendor) => `${account} へのサインインまたは ${vendor} API キーが必要です`,
    needsKey: vendor => `${vendor} API キーが必要です`,
    menuLive: engine => `通話はライブ音声を使用（${engine}）`,
    menuChat: '通話は Voice Chat を使用（ライブではない）',
    menuLiveHint: 'ライブ音声には対応するアカウントまたは API キーが必要です。'
  },
  zh: {
    autoOption: '自动：就绪时实时',
    chatOption: 'Voice Chat（非实时）',
    callLive: engine => `通话按钮将用 ${engine} 开始实时语音。`,
    callChat: '通话按钮将开始 Voice Chat（非实时）。',
    callNotReady: engine => `通话按钮设为 ${engine}，但它还没有准备好，所以通话使用 Voice Chat。`,
    howToLive: '尚未设置实时语音。请在下方连接服务商，或继续使用语音聊天。',
    ready: '已就绪',
    notReady: '未设置',
    needsSignInOrKey: (account, vendor) => `需要登录 ${account} 或 ${vendor} API 密钥`,
    needsKey: vendor => `需要 ${vendor} API 密钥`,
    menuLive: engine => `通话使用实时语音（${engine}）`,
    menuChat: '通话使用 Voice Chat（非实时）',
    menuLiveHint: '实时语音需要受支持的账号或 API 密钥。'
  },
  'zh-hant': {
    autoOption: '自動：就緒時即時',
    chatOption: 'Voice Chat（非即時）',
    callLive: engine => `通話按鈕會用 ${engine} 開始即時語音。`,
    callChat: '通話按鈕會開始 Voice Chat（非即時）。',
    callNotReady: engine => `通話按鈕設為 ${engine}，但它還沒有準備好，所以通話使用 Voice Chat。`,
    howToLive: '尚未設定即時語音。請在下方連接服務商或繼續使用語音聊天。',
    ready: '已就緒',
    notReady: '未設定',
    needsSignInOrKey: (account, vendor) => `需要登入 ${account} 或 ${vendor} API 金鑰`,
    needsKey: vendor => `需要 ${vendor} API 金鑰`,
    menuLive: engine => `通話使用即時語音（${engine}）`,
    menuChat: '通話使用 Voice Chat（非即時）',
    menuLiveHint: '即時語音需要支援的帳號或 API 金鑰。'
  },
  ru: {
    autoOption: 'Авто: живой, когда готов',
    chatOption: 'Voice Chat (не в реальном времени)',
    callLive: engine => `Кнопка звонка запускает живой голос с ${engine}.`,
    callChat: 'Кнопка звонка запускает Voice Chat (не в реальном времени).',
    callNotReady: engine => `Кнопка звонка настроена на ${engine}, но он ещё не готов, поэтому звонки используют Voice Chat.`,
    howToLive: 'Живой голос пока не настроен. Подключите провайдера ниже или продолжайте голосовой чат.',
    ready: 'Готово',
    notReady: 'Не настроено',
    needsSignInOrKey: (account, vendor) => `Нужен вход через ${account} или API-ключ ${vendor}`,
    needsKey: vendor => `Нужен API-ключ ${vendor}`,
    menuLive: engine => `Звонки используют живой голос (${engine})`,
    menuChat: 'Звонки используют Voice Chat (не в реальном времени)',
    menuLiveHint: 'Для живого голоса нужен поддерживаемый аккаунт или ключ API.'
  },
  ar: {
    autoOption: 'تلقائي: مباشر عند الجاهزية',
    chatOption: 'Voice Chat (غير مباشر)',
    callLive: engine => `يبدأ زر الاتصال الصوت المباشر مع ${engine}.`,
    callChat: 'يبدأ زر الاتصال Voice Chat (غير مباشر).',
    callNotReady: engine => `زر الاتصال مضبوط على ${engine}، وهو غير جاهز بعد، لذا تستخدم المكالمات Voice Chat.`,
    howToLive: 'لم يُعدّ الصوت المباشر بعد. اربط مزوّدًا أدناه أو تابع الدردشة الصوتية.',
    ready: 'جاهز',
    notReady: 'غير مُعد',
    needsSignInOrKey: (account, vendor) => `يحتاج إلى تسجيل الدخول باستخدام ${account} أو مفتاح API من ${vendor}`,
    needsKey: vendor => `يحتاج إلى مفتاح API من ${vendor}`,
    menuLive: engine => `تستخدم المكالمات الصوت المباشر (${engine})`,
    menuChat: 'تستخدم المكالمات Voice Chat (غير مباشر)',
    menuLiveHint: 'يحتاج الصوت المباشر إلى حساب مدعوم أو مفتاح API.'
  }
} satisfies Record<BundledLocale, VoiceKindsCopy>

export const voiceKindsCopy = redesignCopy('voiceKinds', copy)

export function useVoiceKindsCopy(): VoiceKindsCopy {
  const { locale } = useI18n()

  return voiceKindsCopy(locale)
}
