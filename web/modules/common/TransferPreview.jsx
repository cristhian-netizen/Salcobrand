import DashboardTable from '../dashboard/DashboardTable';

export default function TransferPreview({rows,columns}) {
  return <DashboardTable rows={rows} columns={columns.map(([key,label])=>[key,label,row=>typeof row[key]==='number'?row[key].toLocaleString('es-CL',{maximumFractionDigits:key==='unitPrice'?2:6}):row[key] ?? '—'])}/>;
}
