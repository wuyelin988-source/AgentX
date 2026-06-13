import { create } from 'zustand'
import { createCronJob, deleteCronJob, getCronLogs, listCronJobs, updateCronJob, type CronJob,  } from '@/lib/api'


export const useCronStore = create<{
  jobs: CronJob[]
  selectedLog: any
  loading: boolean
  load: () => Promise<void>
  create: (body: Partial<CronJob>) => Promise<void>
  update: (id: string, body: Partial<CronJob>) => Promise<void>
  remove: (id: string) => Promise<void>
  loadLog: (id: string) => Promise<void>
}>((set, get) => ({
  jobs: [],
  selectedLog: null,
  loading: false,
  load: async () => {
    set({ loading: true })
    try { set({ jobs: await listCronJobs() }) }
    finally { set({ loading: false }) }
  },
  create: async (body) => { await createCronJob(body); await get().load() },
  update: async (id, body) => { await updateCronJob(id, body); await get().load() },
  remove: async (id) => { await deleteCronJob(id); set({ selectedLog: null }); await get().load() },
  loadLog: async (id) => { set({ selectedLog: await getCronLogs(id) }) },
}))
