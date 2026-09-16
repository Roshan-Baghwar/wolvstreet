import Modal from '../../components/Modal'
import { useEffect, useState } from 'react'
import { Check, Package, Pencil, Plus, X } from 'lucide-react'
import { useSearchParams } from 'react-router-dom'
import { createProduct, getProductManagementSummaries, listProducts, updateProduct } from '../../api/products'
import './Products.css'

const TYPES = [['academy', 'Academy'], ['lab', 'WOLVS Lab'], ['wolvs_floor', 'WOLVS Floor']]
const CYCLES = [['one_time', 'One-time'], ['monthly', 'Monthly']]

function labelFor(options, value) {
  return options.find(([key]) => key === value)?.[1] || `Unknown (${value})`
}

function formatMoney(value) {
  return new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 2 }).format(Number(value))
}

function ProductForm({ product, onSaved, onCancel }) {
  const isEditing = Boolean(product)
  const [form, setForm] = useState({
    name: product?.name || '', type: product?.type || 'academy', price: product?.price ?? '',
    billing_cycle: product?.type === 'academy' ? 'one_time' : product?.type === 'lab' ? 'monthly' : product?.billing_cycle || 'one_time', duration_months: product?.duration_months ?? '',
    is_active: product?.is_active ?? true,
  })
  const [error, setError] = useState('')
  const [isSaving, setIsSaving] = useState(false)

  function updateField(event) {
    const { name, value, checked, type } = event.target
    setForm((current) => ({ ...current, [name]: type === 'checkbox' ? checked : value, ...(name === 'type' && value === 'academy' ? { billing_cycle: 'one_time' } : {}), ...(name === 'type' && value === 'lab' ? { billing_cycle: 'monthly', price: '4999.00', duration_months: '' } : {}) }))
  }

  async function handleSubmit(event) {
    event.preventDefault()
    if (isSaving) return
    setError('')
    const price = Number(form.price)
    const duration = form.duration_months === '' ? null : Number(form.duration_months)
    if (form.type === 'academy' && (form.billing_cycle !== 'one_time' || !duration)) return setError('Academy requires one-time billing and a positive duration.')
    if (form.type === 'lab' && (form.billing_cycle !== 'monthly' || price !== 4999 || duration !== null)) return setError('WOLVS Lab requires INR 4,999 monthly pricing and no course duration.')
    if (!form.name.trim()) return setError('Name must not be blank.')
    if (!Number.isFinite(price) || price < 0) return setError('Price must be zero or greater.')
    if (duration !== null && (!Number.isInteger(duration) || duration <= 0)) return setError('Duration must be a positive whole number.')
    if (product?.is_active && !form.is_active && !window.confirm('Retire this product? Historical enrollments remain. It will be removed from new Academy enrollment choices.')) return
    setIsSaving(true)
    try {
      const payload = {
        name: form.name.trim(), price: form.price, billing_cycle: form.billing_cycle,
        duration_months: duration, is_active: form.is_active,
        ...(!isEditing ? { type: form.type } : {}),
      }
      onSaved(isEditing ? await updateProduct(product.id, payload) : await createProduct(payload))
    } catch (requestError) {
      setError(requestError.message || `Unable to ${isEditing ? 'update' : 'create'} this product.`)
    } finally { setIsSaving(false) }
  }

  return <Modal onClose={onCancel} busy={isSaving} aria-labelledby="product-form-title"><div className="product-dialog-backdrop" onMouseDown={(event) => event.target === event.currentTarget && !isSaving && onCancel()}>
    <section className="product-dialog" aria-labelledby="product-form-title">
      <header><div><span>PRODUCT CATALOG</span><h2 id="product-form-title">{isEditing ? 'Edit Product' : 'Create Product'}</h2></div><button type="button" onClick={onCancel} disabled={isSaving} aria-label="Close product form"><X size={19} /></button></header>
      <form onSubmit={handleSubmit}>
        {error && <div className="product-alert error form-wide" role="alert">{error}</div>}
        <label className="form-wide"><span>Name</span><input name="name" value={form.name} onChange={updateField} disabled={isSaving} autoFocus required /></label>
        {isEditing ? <div className="product-type-readonly"><span>Product Type</span><strong>{labelFor(TYPES, form.type)}</strong><small>Product type is fixed after creation.</small></div> : <label><span>Product Type</span><select name="type" value={form.type} onChange={updateField} disabled={isSaving}>{TYPES.map(([value, label]) => <option value={value} key={value}>{label}</option>)}</select></label>}
        <label><span>Price</span><input type="number" name="price" min="0" step="0.01" value={form.price} onChange={updateField} disabled={isSaving || form.type === 'lab'} required /></label>
        <label><span>Billing Cycle</span><select name="billing_cycle" value={form.billing_cycle} onChange={updateField} disabled={isSaving || form.type === 'lab'}>{(form.type === 'academy' ? CYCLES.filter(([value]) => value === 'one_time') : form.type === 'lab' ? CYCLES.filter(([value]) => value === 'monthly') : CYCLES).map(([value, label]) => <option value={value} key={value}>{label}</option>)}</select></label>
        <label><span>Duration Months {form.type !== 'academy' && <small>{form.type === 'lab' ? 'Not applicable' : 'Optional'}</small>}</span><input type="number" name="duration_months" required={form.type === 'academy'} min="1" step="1" value={form.duration_months} onChange={updateField} disabled={isSaving || form.type === 'lab'} placeholder={form.type === 'academy' ? 'Required' : 'Open-ended'} /></label>
        {form.type === 'lab' && <p className="form-wide">Launch policy: INR 4,999 per month through the dedicated Lab membership lifecycle.</p>}
        {form.type === 'wolvs_floor' && <p className="form-wide" role="note">WOLVS Floor is lead-only. Catalog visibility does not enable enrollment, billing, payments, or subscriptions.</p>}
        {isEditing && form.type === 'academy' && <p className="form-wide">Duration changes affect unused future milestones. Existing paid or used milestones cannot be removed. Legacy Academy configurations must be corrected before saving this form.</p>}
        <label className="product-active-control"><input type="checkbox" name="is_active" checked={form.is_active} onChange={updateField} disabled={isSaving} /><span>{form.type === 'wolvs_floor' ? 'Visible in the planned product catalog' : 'Active and available under product enrollment rules'}</span></label>
        <div className="product-form-actions form-wide"><button type="button" className="secondary-button" onClick={onCancel} disabled={isSaving}>Cancel</button><button type="submit" className="primary-button" disabled={isSaving}>{isSaving ? (isEditing ? 'Saving...' : 'Creating...') : (isEditing ? 'Save Changes' : 'Create Product')}</button></div>
      </form>
    </section>
  </div></Modal>
}

export default function Products() {
  const [searchParams, setSearchParams] = useSearchParams()
  const [retry, setRetry] = useState(0)
  const [products, setProducts] = useState([])
  const [summaries, setSummaries] = useState({})
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [formProduct, setFormProduct] = useState(undefined)
  const [formOpen, setFormOpen] = useState(false)
  const [lifecycleId, setLifecycleId] = useState('')

  useEffect(() => {
    if (searchParams.get('action') !== 'create') return
    setFormProduct(undefined)
    setFormOpen(true)
    setSuccess('')
    const next = new URLSearchParams(searchParams)
    next.delete('action')
    setSearchParams(next, { replace: true })
  }, [searchParams, setSearchParams])

  useEffect(() => {
    let current = true
    setIsLoading(true); setError('')
    Promise.all([listProducts(), getProductManagementSummaries()]).then(([items, counts]) => {
      if (!current) return
      setProducts(items)
      setSummaries(Object.fromEntries(counts.map((summary) => [summary.product_id, summary])))
    }).catch((requestError) => { if (current) setError(requestError.message || 'Unable to load products.') })
      .finally(() => { if (current) setIsLoading(false) })
    return () => { current = false }
  }, [retry])

  function openCreate() { setFormProduct(undefined); setFormOpen(true); setSuccess('') }
  function handleSaved(saved) {
    setProducts((current) => current.some(({ id }) => id === saved.id) ? current.map((item) => item.id === saved.id ? saved : item) : [...current, saved])
    setSummaries((current) => ({ ...current, [saved.id]: current[saved.id] || { product_id: saved.id, total_enrollment_count: 0, active_enrollment_count: 0 } }))
    setFormOpen(false); setSuccess(`Product ${formProduct ? 'updated' : 'created'} successfully.`); setError('')
  }

  async function toggleLifecycle(product) {
    if (lifecycleId) return
    if (product.is_active && !window.confirm('Retire this product? Historical enrollments remain. It will be removed from new Academy enrollment choices.')) return
    setLifecycleId(product.id); setError(''); setSuccess('')
    try {
      const updated = await updateProduct(product.id, { is_active: !product.is_active })
      setProducts((current) => current.map((item) => item.id === updated.id ? updated : item))
      setSuccess(updated.is_active ? 'Product reactivated.' : 'Product retired. Existing enrollments are preserved.')
    } catch (requestError) { setError(requestError.message || 'Unable to update product status.') }
    finally { setLifecycleId('') }
  }

  return <div className="products-page admin-page core-page">
    <header className="products-page-header admin-page-header"><div><span className="admin-page-kicker">CATALOG MANAGEMENT</span><h2 className="admin-page-title">Products</h2><p className="admin-page-description">Manage Academy, WOLVS Lab, and WOLVS Floor offerings without affecting historical enrollment fees.</p></div><button type="button" className="primary-button admin-button" onClick={openCreate}><Plus size={16} /> Create Product</button></header>
    {error && <div className="product-alert error" role="alert">{error} <button type="button" onClick={() => setRetry(n => n + 1)}>Retry</button></div>}
    {success && <div className="product-alert success" role="status"><Check size={15} /> {success}</div>}
    {isLoading ? <div className="products-loading" role="status">Loading products...</div> : error ? null : products.length === 0 ? <div className="products-empty"><Package size={30} /><h3>No products yet</h3><p>Create the first catalog item so administrators can enroll students .</p><button type="button" className="primary-button" onClick={openCreate}>Create your first product</button></div> : <div className="product-grid">{products.map((product) => {
      const summary = summaries[product.id] || { total_enrollment_count: 0, active_enrollment_count: 0 }
      return <article className={`product-card ${product.is_active ? '' : 'retired'}`} key={product.id}>
        <div className="product-card-top"><span className="product-icon"><Package size={18} /></span><span className={`product-status ${product.is_active ? 'active' : 'inactive'}`}>{product.is_active ? 'Active' : 'Inactive'}</span></div>
        <h3>{product.name}</h3>{product.type === 'academy' && (product.billing_cycle !== 'one_time' || !product.duration_months) && <p role="note">Legacy unsupported Academy configuration · unavailable for new enrollment</p>}{product.type === 'lab' && <p role="note">Academy eligibility required · membership billing · no cohort</p>}{product.type === 'wolvs_floor' && <p role="note">Planned · lead capture only · enrollment and billing unavailable · subscriptions unavailable</p>}<p className="product-type">{labelFor(TYPES, product.type)}</p>
        <strong className="product-price">{formatMoney(product.price)}</strong>
        <p className="product-terms">{labelFor(CYCLES, product.billing_cycle)}{product.duration_months ? ` · ${product.duration_months} months` : ' · Open-ended'}</p>
        <p className="product-usage">{summary.total_enrollment_count} {summary.total_enrollment_count === 1 ? 'enrollment' : 'enrollments'} · {summary.active_enrollment_count} active</p>
        <footer><button type="button" disabled={Boolean(lifecycleId)} onClick={() => { setFormProduct(product); setFormOpen(true); setSuccess('') }}><Pencil size={14} /> Edit</button><button type="button" className={product.is_active ? 'retire' : 'reactivate'} onClick={() => toggleLifecycle(product)} disabled={Boolean(lifecycleId)}>{lifecycleId === product.id ? 'Updating...' : product.is_active ? 'Retire Product' : 'Reactivate Product'}</button></footer>
      </article>
    })}</div>}
    {formOpen && <ProductForm product={formProduct} onSaved={handleSaved} onCancel={() => setFormOpen(false)} />}
  </div>
}
