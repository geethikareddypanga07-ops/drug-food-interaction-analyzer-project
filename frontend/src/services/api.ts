import axios from 'axios';
import type {
  AnalysisResponse,
  AutocompleteItem,
  EvidenceResponse,
  ManagementResponse,
} from '../types/analysis';
import { API_BASE_URL } from '../utils/constants';

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
  timeout: 30000,
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('auth_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem('auth_token');
      localStorage.removeItem('user_data');
    }
    return Promise.reject(error);
  }
);

export const analysisService = {
  analyze: async (
    drugName: string,
    foodName: string,
    doseLevel = 'standard'
  ): Promise<AnalysisResponse> => {
    const response = await api.post<AnalysisResponse>('/api/interactions/analyze', {
      drug_name: drugName,
      food_name: foodName,
      dose_level: doseLevel,
    });
    return response.data;
  },

  getSuggestions: async (query: string): Promise<string[]> => {
    const response = await api.get<string[]>('/suggestions', {
      params: { q: query },
    });
    return response.data;
  },

  getDrugSuggestions: async (query: string): Promise<string[]> => {
    try {
      const response = await api.get<string[]>('/api/drugs/suggestions', {
        params: { q: query },
      });
      return response.data;
    } catch {
      return [];
    }
  },

  getDrugAutocomplete: async (query: string): Promise<AutocompleteItem[]> => {
    try {
      const response = await api.get<AutocompleteItem[]>('/api/drugs/autocomplete', {
        params: { q: query },
      });
      return response.data;
    } catch {
      return [];
    }
  },

  getFoodSuggestions: async (query: string): Promise<string[]> => {
    try {
      const response = await api.get<string[]>('/api/foods/suggestions', {
        params: { q: query },
      });
      return response.data;
    } catch {
      return [];
    }
  },

  getFoodAutocomplete: async (query: string): Promise<AutocompleteItem[]> => {
    try {
      const response = await api.get<AutocompleteItem[]>('/api/foods/autocomplete', {
        params: { q: query },
      });
      return response.data;
    } catch {
      return [];
    }
  },

  searchDrugs: async (query = '') => {
    try {
      const res = await api.get('/api/drugs/search', { params: { q: query } });
      return res.data;
    } catch {
      return [];
    }
  },

  searchFoods: async (query = '') => {
    try {
      const res = await api.get('/api/foods/search', { params: { q: query } });
      return res.data;
    } catch {
      return [];
    }
  },

  getHistory: async () => {
    try {
      const res = await api.get('/api/history');
      return res.data;
    } catch {
      const saved = localStorage.getItem('local_history');
      return saved ? JSON.parse(saved) : [];
    }
  },

  deleteHistoryItem: async (id: number) => {
    try {
      await api.delete(`/api/history/${id}`);
    } catch {
      const saved = localStorage.getItem('local_history');
      if (saved) {
        const arr = JSON.parse(saved).filter((item: any) => item.id !== id);
        localStorage.setItem('local_history', JSON.stringify(arr));
      }
    }
  },

  healthCheck: async () => {
    const response = await api.get('/api/health');
    return response.data;
  },

  getEvidence: async (
    drugName: string,
    foodName: string,
    drugProvenance?: any,
    foodProvenance?: any
  ): Promise<EvidenceResponse> => {
    const response = await api.post<EvidenceResponse>(
      '/api/interactions/evidence',
      {
        drug_name: drugName,
        food_name: foodName,
        drug_provenance: drugProvenance,
        food_provenance: foodProvenance,
      },
      { timeout: 35000 }
    );
    return response.data;
  },

  getManagementPlan: async (
    analysisResult: AnalysisResponse,
    evidenceResult?: EvidenceResponse | null
  ): Promise<ManagementResponse> => {
    const response = await api.post<ManagementResponse>(
      '/api/interactions/management',
      {
        drug_name: analysisResult.drug,
        food_name: analysisResult.food,
        analysis_result: analysisResult,
        evidence_result: evidenceResult ?? undefined,
      },
      { timeout: 35000 }
    );
    return response.data;
  },

  downloadPdfReport: async (
    analysisResult: AnalysisResponse,
    evidenceResult?: EvidenceResponse | null,
    managementResult?: ManagementResponse | null
  ): Promise<string> => {
    const response = await api.post(
      '/api/interactions/report/pdf',
      {
        drug_name: analysisResult.drug,
        food_name: analysisResult.food,
        analysis_result: analysisResult,
        evidence_result: evidenceResult ?? undefined,
        management_result: managementResult ?? undefined,
      },
      { responseType: 'blob', timeout: 45000 }
    );

    const cd: string = response.headers?.['content-disposition'] || '';
    const match = /filename="?([^"]+)"?/i.exec(cd);
    const filename =
      match?.[1] ||
      `DFI_Report_${analysisResult.drug}_${analysisResult.food}`.replace(/[^A-Za-z0-9._-]+/g, '_') +
        '.pdf';

    const blob = new Blob([response.data], { type: 'application/pdf' });
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(url);
    return filename;
  },
};

export const authService = {
  login: async (email: string, password: string) => {
    const res = await api.post('/api/auth/login', { email, password });
    if (res.data.access_token) {
      localStorage.setItem('auth_token', res.data.access_token);
      localStorage.setItem('user_data', JSON.stringify(res.data.user));
    }
    return res.data;
  },

  register: async (email: string, password: string, fullName?: string) => {
    const res = await api.post('/api/auth/register', {
      email,
      password,
      full_name: fullName,
    });
    if (res.data.access_token) {
      localStorage.setItem('auth_token', res.data.access_token);
      localStorage.setItem('user_data', JSON.stringify(res.data.user));
    }
    return res.data;
  },

  logout: () => {
    localStorage.removeItem('auth_token');
    localStorage.removeItem('user_data');
  },

  getCurrentUser: () => {
    const raw = localStorage.getItem('user_data');
    return raw ? JSON.parse(raw) : null;
  },
};

export const cypService = {
  getAllEnzymes: async () => {
    const res = await api.get('/api/enzymes');
    return res.data;
  },

  getEnzymeDetail: async (symbol: string) => {
    const res = await api.get(`/api/enzymes/${symbol}`);
    return res.data;
  },

  simulateClash: async (drugName: string, foodName: string) => {
    const res = await api.post('/api/enzymes/simulate', {
      drug_name: drugName,
      food_name: foodName,
    });
    return res.data;
  },
};

export const csvService = {
  uploadCSV: async (file: File) => {
    const formData = new FormData();
    formData.append('file', file);

    const response = await api.post('/api/interactions/upload-csv', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });

    return response.data;
  },
};

export default api;
