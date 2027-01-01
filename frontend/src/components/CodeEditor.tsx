import CodeMirror from '@uiw/react-codemirror'
import { python } from '@codemirror/lang-python'

export function CodeEditor({
  value,
  onChange,
  disabled = false,
}: {
  value: string
  onChange: (value: string) => void
  disabled?: boolean
}) {
  return (
    <CodeMirror
      aria-label="Python solution editor"
      basicSetup={{ foldGutter: false }}
      editable={!disabled}
      extensions={[python()]}
      height="24rem"
      onChange={onChange}
      readOnly={disabled}
      theme="dark"
      value={value}
    />
  )
}
