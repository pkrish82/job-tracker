import { type FormEvent, useState } from 'react'
import { Link } from 'react-router'
import { type Tag, useCreateTag, useDeleteTag, useTags } from '../api/tags'

export function TagsPage() {
  const tags = useTags()
  const create = useCreateTag()
  const remove = useDeleteTag()
  const [name, setName] = useState('')

  const onCreate = (event: FormEvent) => {
    event.preventDefault()
    if (name.trim()) {
      create.mutate(name.trim(), { onSuccess: () => setName('') })
    }
  }

  const onDelete = (tag: Tag) => {
    if (window.confirm(`Delete the tag “${tag.name}”? It is removed from every application.`)) {
      remove.mutate(tag.id)
    }
  }

  return (
    <div className="stack">
      <h1>Tags</h1>

      <form className="inline-form" onSubmit={onCreate}>
        <input
          aria-label="New tag name"
          placeholder="New tag"
          maxLength={50}
          value={name}
          onChange={(e) => setName(e.target.value)}
        />
        <button type="submit" disabled={create.isPending || !name.trim()}>
          Add tag
        </button>
      </form>
      {create.isError && <p className="error">{create.error.message}</p>}
      {remove.isError && <p className="error">{remove.error.message}</p>}

      {tags.isPending && <p>Loading…</p>}
      {tags.isError && <p className="error">{tags.error.message}</p>}
      {tags.data?.total === 0 && <p className="muted">No tags yet.</p>}
      {tags.data && tags.data.total > 0 && (
        <ul className="company-list">
          {tags.data.items.map((t) => (
            <li key={t.id}>
              <Link to={`/?tag=${t.id}`}>{t.name}</Link>
              <button
                type="button"
                className="danger"
                onClick={() => onDelete(t)}
                disabled={remove.isPending}
              >
                Delete
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
