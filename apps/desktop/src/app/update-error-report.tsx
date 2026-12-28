import { CopyButton } from '@/components/ui/copy-button'

export const UPDATE_OUTPUT_LABEL = 'update-output.log'

export function UpdateErrorReport({ log, message }: { log: readonly string[]; message: string }) {
  const report = [message, ...log].join('\n')

  return (
    <details className="min-w-0 rounded-lg border border-current/10 p-3">
      <summary className="cursor-pointer text-sm">{UPDATE_OUTPUT_LABEL}</summary>
      <pre className="my-3 max-h-52 overflow-auto whitespace-pre-wrap break-words text-xs">{report}</pre>
      <CopyButton appearance="inline" text={report} />
    </details>
  )
}
