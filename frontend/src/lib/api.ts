import { z } from "zod";

const ArchitectureOptionSchema = z.object({
  id: z.enum(["x86_64", "arm64", "x64_arm64"]),
  label: z.string(),
  supported: z.boolean(),
  reason: z.string().nullable(),
});

const HostSchema = z.object({
  hostArchitecture: z.string(),
  logicalCpuCount: z.number().int().positive(),
  totalMemoryMb: z.number().int().positive().nullable(),
  vboxAvailable: z.boolean(),
  vboxVersion: z.string().nullable(),
  hardwareVirtualization: z.boolean().nullable(),
  defaultMachineFolder: z.string().nullable(),
  gpuDevices: z.array(z.string()),
  architectures: z.array(ArchitectureOptionSchema),
  graphics: z.object({
    controller: z.string(),
    threeDAccelerationConfigurable: z.boolean(),
    note: z.string(),
  }),
});

const VmSchema = z.object({
  name: z.string(),
  uuid: z.string().optional(),
  state: z.string().optional(),
  osType: z.string().optional(),
  memoryMb: z.number().int().nonnegative().optional(),
  vcpuCount: z.number().int().nonnegative().optional(),
  graphicsController: z.string().optional(),
  accelerate3d: z.boolean().optional(),
});

const VmListSchema = z.object({ items: z.array(VmSchema) });
const CreatedVmSchema = z.object({ item: VmSchema });
const MessageSchema = z.object({ message: z.string() });
const ErrorSchema = z.object({ error: z.string() });

export type HostInfo = z.infer<typeof HostSchema>;
export type VirtualMachine = z.infer<typeof VmSchema>;

export interface CreateVmPayload {
  name: string;
  architecture: "x86_64" | "arm64" | "x64_arm64";
  memoryMb: number;
  vcpuCount: number;
  cpuExecutionCap: number;
  diskSizeGb: number;
  vramMb: number;
  accelerate3d: boolean;
  isoPath: string;
}

export class ApiError extends Error {
  constructor(message: string, readonly status: number) {
    super(message);
    this.name = "ApiError";
  }
}

async function request<S extends z.ZodType>(schema: S, path: string, init?: RequestInit): Promise<z.infer<S>> {
  let response: Response;
  try {
    response = await fetch(path, {
      ...init,
      headers: { "Content-Type": "application/json", ...init?.headers },
      signal: init?.signal ?? AbortSignal.timeout(10_000),
    });
  } catch (error: unknown) {
    const message = error instanceof Error ? error.message : "تعذّر الاتصال بالخدمة المحلية.";
    throw new ApiError(`تعذّر الاتصال بـ Digita VM: ${message}`, 0);
  }
  const body: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const parsedError = ErrorSchema.safeParse(body);
    throw new ApiError(parsedError.success ? parsedError.data.error : `فشل الطلب (HTTP ${response.status}).`, response.status);
  }
  return schema.parse(body);
}

export const api = {
  host: (init?: RequestInit) => request(HostSchema, "/api/v1/host", init),
  machines: (init?: RequestInit) => request(VmListSchema, "/api/v1/vms", init),
  createMachine: (payload: CreateVmPayload) =>
    request(CreatedVmSchema, "/api/v1/vms", { method: "POST", body: JSON.stringify(payload) }),
  startMachine: (name: string) =>
    request(MessageSchema, `/api/v1/vms/${encodeURIComponent(name)}/start`, { method: "POST", body: "{}" }),
  stopMachine: (name: string) =>
    request(MessageSchema, `/api/v1/vms/${encodeURIComponent(name)}/stop`, { method: "POST", body: "{}" }),
};
