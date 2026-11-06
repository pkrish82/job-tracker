import { type FormEvent, useState } from 'react'
import { type Application, useUpdateApplication } from '../api/applications'
import { useCreateTag, useTags } from '../api/tags'

/** Toggle an application's tags, or create a new one and attach it straight away. */
export function TagEditor({ application }: { application: Application }) {
  const tags = useTags()
  const update = useUpdateApplication()
  const create = useCreateTag()
  const [name, setName] = useState('')

  const selected = application.tags.map((t) => t.id)
  const busy = update.isPending || create.isPending

  const save = (tagIds: string[]) =>
    update.mutateAsync({ id: application.id, body: { tag_ids: tagIds } })

  const toggle = (id: string) => {
    // Failures are shown from update.error below.
    save(selected.includes(id) ? selected.filter((t) => t !== id) : [...selected, id]).catch(
      () => undefined,
    )
  }

  const onCreate = async (event: FormEvent) => {
    event.preventDefault()
    if (!name.trim()) {
      return
    }
    try {
      const tag = await create.mutateAsync(name.trim())
      await save([...selected, tag.id])
      setName('')
    } catch {
      // Shown from create.error / update.error below.
    }
  }

  return (
    <section className="panel">
      <h2>Tags</h2>
      {tags.isError && <p className="error">{tags.error.message}</p>}
      {tags.data && tags.data.total === 0 && <p className="muted">No tags yet.</p>}
      <div className="tag-list">
        {tags.data?.items.map((t) => (
          <button
            key={t.id}
            type="button"
            className="tag tag-toggle"
            aria-pressed={selected.includes(t.id)}
            disabled={busy}
            onClick={() => toggle(t.id)}
          >
            {t.name}
          </button>
        ))}
      </div>
      <form className="inline-form" onSubmit={onCreate}>
        <input
          aria-label="New tag name"
          placeholder="New tag"
          maxLength={50}
          value={name}
          onChange={(e) => setName(e.target.value)}
        />
        <button type="submit" disabled={busy || !name.trim()}>
          Add
        </button>
      </form>
      {create.isError && <p className="error">{create.error.message}</p>}
      {update.isError && <p className="error">{update.error.message}</p>}
    </section>
  )
}
