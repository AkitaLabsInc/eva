import type { CloudSignInRequiredError } from '@/lib/browser-transport'
import {
  clearCloudSignInRefused,
  cloudSignInNoticeId,
  markCloudSignInRefused,
  onCloudSignInRefused
} from '@/lib/cloud-signin-refusal'
import { dismissNotification, notify } from '@/store/notifications'

export function reportRetiredConnection(refusal: CloudSignInRequiredError) {
  markCloudSignInRefused(refusal.connectionId, refusal)
  notify({
    id: cloudSignInNoticeId(refusal.connectionId),
    kind: 'warning',
    message: 'Choose this device or a direct gateway in Settings.',
    title: 'Hosted connection unavailable'
  })
}

export function cloudSignInAnswered(connectionId: string) {
  clearCloudSignInRefused(connectionId)
  dismissNotification(cloudSignInNoticeId(connectionId))
}

export function listenForCloudSignIn(): () => void {
  return onCloudSignInRefused(reportRetiredConnection)
}
