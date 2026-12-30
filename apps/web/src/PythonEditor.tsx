import { useEffect, useRef } from 'react'
import { EditorView, keymap, lineNumbers, highlightActiveLine } from '@codemirror/view'
import { EditorState } from '@codemirror/state'
import { python } from '@codemirror/lang-python'
import { syntaxHighlighting, defaultHighlightStyle, bracketMatching } from '@codemirror/language'
import { defaultKeymap, history, historyKeymap } from '@codemirror/commands'

export default function PythonEditor({ value, onChange }: { value: string; onChange: (text: string) => void }) {
  const host = useRef<HTMLDivElement>(null)
  const change = useRef(onChange)
  const initial = useRef(value)
  const editor = useRef<EditorView | null>(null)
  useEffect(() => { change.current = onChange }, [onChange])
  useEffect(() => {
    const view = new EditorView({
      parent: host.current!,
      state: EditorState.create({
        doc: initial.current,
        extensions: [
          python(), lineNumbers(), history(), highlightActiveLine(), bracketMatching(),
          keymap.of([...defaultKeymap, ...historyKeymap]), syntaxHighlighting(defaultHighlightStyle),
          EditorView.lineWrapping, EditorState.tabSize.of(4),
          EditorView.contentAttributes.of({ 'aria-label': 'Python 3 response', spellcheck: 'false' }),
          EditorView.updateListener.of(update => {
            if (update.docChanged) change.current(update.state.doc.toString())
          }),
        ],
      }),
    })
    editor.current = view
    return () => view.destroy()
  }, [])
  useEffect(() => {
    const view = editor.current
    if (view && value !== view.state.doc.toString()) {
      view.dispatch({ changes: { from: 0, to: view.state.doc.length, insert: value } })
    }
  }, [value])
  return <div className="python-editor" ref={host} />
}
