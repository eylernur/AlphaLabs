export default function MaterialsTable({ materials }) {
  if (!materials?.length) return <p className="text-sm text-gray-400">No materials listed.</p>

  return (
    <div className="overflow-x-auto -mx-6">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-gray-100 text-left">
            <th className="px-6 py-2 font-medium text-gray-500 text-xs uppercase tracking-wide">Material</th>
            <th className="px-3 py-2 font-medium text-gray-500 text-xs uppercase tracking-wide">Catalog #</th>
            <th className="px-3 py-2 font-medium text-gray-500 text-xs uppercase tracking-wide">Supplier</th>
            <th className="px-3 py-2 font-medium text-gray-500 text-xs uppercase tracking-wide">Qty</th>
            <th className="px-3 py-2 font-medium text-gray-500 text-xs uppercase tracking-wide text-right">Unit</th>
            <th className="px-6 py-2 font-medium text-gray-500 text-xs uppercase tracking-wide text-right">Total</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-gray-50">
          {materials.map((m, i) => (
            <tr key={i} className="hover:bg-gray-50 transition-colors">
              <td className="px-6 py-2.5 font-medium text-gray-900">{m.name}</td>
              <td className="px-3 py-2.5 text-gray-500 font-mono text-xs">
                {m.catalog_number?.startsWith('VERIFY') ? (
                  <span className="text-amber-600">{m.catalog_number}</span>
                ) : (
                  m.catalog_number || '—'
                )}
              </td>
              <td className="px-3 py-2.5 text-gray-600">{m.supplier || '—'}</td>
              <td className="px-3 py-2.5 text-gray-600">{m.quantity || '—'}</td>
              <td className="px-3 py-2.5 text-gray-600 text-right">{m.unit_cost || '—'}</td>
              <td className="px-6 py-2.5 text-gray-900 text-right font-medium">{m.total_cost || '—'}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
