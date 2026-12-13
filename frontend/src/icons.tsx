type IconName = 'overview' | 'products' | 'warehouses' | 'vendors' | 'orders' | 'shipments' | 'datasets' | 'predictive' | 'research' | 'insights'
  | 'menu' | 'moon' | 'sun' | 'search' | 'arrow' | 'close'

const paths: Record<IconName, React.ReactNode> = {
  overview: <><rect x="3" y="3" width="7" height="7" /><rect x="14" y="3" width="7" height="7" /><rect x="3" y="14" width="7" height="7" /><rect x="14" y="14" width="7" height="7" /></>,
  products: <><path d="m3 7 9-4 9 4-9 4-9-4Z" /><path d="M3 7v10l9 4 9-4V7M12 11v10" /></>,
  warehouses: <><path d="M3 21V8l9-5 9 5v13M3 21h18M7 21v-8h10v8M7 10h.01M12 10h.01M17 10h.01" /></>,
  vendors: <><path d="M4 21v-3a4 4 0 0 1 4-4h8a4 4 0 0 1 4 4v3M12 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8Z" /></>,
  orders: <><path d="M7 3h10l3 3v15H4V3h3ZM8 10h8M8 14h8M8 18h5" /></>,
  shipments: <><path d="M3 7h11v10H3zM14 10h4l3 3v4h-7M7 20a2 2 0 1 0 0-4 2 2 0 0 0 0 4ZM18 20a2 2 0 1 0 0-4 2 2 0 0 0 0 4Z" /></>,
  datasets: <><ellipse cx="12" cy="5" rx="8" ry="3" /><path d="M4 5v7c0 1.7 3.6 3 8 3s8-1.3 8-3V5M4 12v7c0 1.7 3.6 3 8 3s8-1.3 8-3v-7" /></>,
  predictive: <><path d="M3 19h18M5 16l4-5 4 3 6-8" /><circle cx="19" cy="6" r="1" /></>,
  research: <><path d="M5 3h14M8 3v7l-4 8a2 2 0 0 0 2 3h12a2 2 0 0 0 2-3l-4-8V3M7 16h10" /></>,
  insights: <><path d="M4 20V10m5 10V4m5 16v-7m5 7V8M2 20h20" /></>,
  menu: <path d="M4 6h16M4 12h16M4 18h16" />,
  moon: <path d="M20 15.5A8 8 0 0 1 8.5 4 8 8 0 1 0 20 15.5Z" />,
  sun: <><circle cx="12" cy="12" r="4" /><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41m11.32 11.32 1.41 1.41M2 12h2m16 0h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41" /></>,
  search: <><circle cx="11" cy="11" r="7" /><path d="m16 16 5 5" /></>,
  arrow: <><path d="M5 12h14m-6-6 6 6-6 6" /></>,
  close: <path d="M5 5 19 19M19 5 5 19" />,
}

export function Icon({ name }: { name: IconName }) {
  return <svg aria-hidden="true" focusable="false" viewBox="0 0 24 24" fill="none"
    stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
    {paths[name]}
  </svg>
}
