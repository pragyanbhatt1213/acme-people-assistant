import type {
  BalanceData,
  EmployeeSummary,
  HistoryData,
  LoginOption,
  PolicyData,
  ProfileData,
} from '../../types';

export interface MockEmployeeRecord {
  summary: EmployeeSummary;
  profile: ProfileData;
  balance: BalanceData;
  history: HistoryData;
}

export const MOCK_EMPLOYEES: MockEmployeeRecord[] = [
  {
    summary: {
      employee_code: '1001',
      name: 'Alex Morgan',
      first_name: 'Alex',
    },
    profile: {
      employee_code: '1001',
      name: 'Alex Morgan',
      department: 'Product Engineering',
      designation: 'Senior Frontend Engineer',
      manager_name: 'Priya Sharma',
      join_date: '2022-03-14',
      location: 'San Francisco',
    },
    balance: {
      year: 2026,
      items: [
        {
          leave_type: 'Annual',
          allocated: 18,
          used: 6,
          remaining: 12,
          pending: 3,
        },
        {
          leave_type: 'Sick',
          allocated: 10,
          used: 2,
          remaining: 8,
          pending: 0,
        },
        {
          leave_type: 'Casual',
          allocated: 8,
          used: 3,
          remaining: 5,
          pending: 0,
        },
      ],
      totals: {
        allocated: 36,
        used: 11,
        remaining: 25,
      },
      totals_complete: true,
      unavailable_types: [],
    },
    history: {
      limit: 10,
      items: [
        {
          leave_type: 'Annual',
          start_date: '2026-10-12',
          end_date: '2026-10-14',
          days: 3,
          status: 'approved',
        },
        {
          leave_type: 'Sick',
          start_date: '2026-11-02',
          end_date: '2026-11-02',
          days: 1,
          status: 'approved',
        },
        {
          leave_type: 'Casual',
          start_date: '2026-12-18',
          end_date: '2026-12-19',
          days: 2,
          status: 'pending',
        },
      ],
    },
  },
  {
    summary: {
      employee_code: '1002',
      name: 'Priya Sharma',
      first_name: 'Priya',
    },
    profile: {
      employee_code: '1002',
      name: 'Priya Sharma',
      department: 'Product Engineering',
      designation: 'Engineering Manager',
      manager_name: null,
      join_date: '2020-06-01',
      location: 'Bengaluru',
    },
    balance: {
      year: 2026,
      items: [
        {
          leave_type: 'Annual',
          allocated: 20,
          used: 5,
          remaining: 15,
          pending: 0,
        },
        {
          leave_type: 'Sick',
          allocated: 10,
          used: 1,
          remaining: 9,
          pending: 0,
        },
        {
          leave_type: 'Casual',
          allocated: 8,
          used: 2,
          remaining: 6,
          pending: 1,
        },
      ],
      totals: {
        allocated: 38,
        used: 8,
        remaining: 30,
      },
      totals_complete: true,
      unavailable_types: [],
    },
    history: {
      limit: 10,
      items: [
        {
          leave_type: 'Casual',
          start_date: '2026-12-21',
          end_date: '2026-12-21',
          days: 1,
          status: 'pending',
        },
        {
          leave_type: 'Annual',
          start_date: '2026-08-10',
          end_date: '2026-08-14',
          days: 5,
          status: 'approved',
        },
      ],
    },
  },
  {
    summary: {
      employee_code: '1003',
      name: 'Rahul Verma',
      first_name: 'Rahul',
    },
    profile: {
      employee_code: '1003',
      name: 'Rahul Verma',
      department: 'Platform Infrastructure',
      designation: 'Staff Systems Engineer',
      manager_name: 'Priya Sharma',
      join_date: '2021-09-20',
      location: 'Bengaluru',
    },
    balance: {
      year: 2026,
      items: [
        {
          leave_type: 'Annual',
          allocated: 18,
          used: 8,
          remaining: 10,
          pending: 0,
        },
        {
          leave_type: 'Sick',
          allocated: 10,
          used: 3,
          remaining: 7,
          pending: 0,
        },
        {
          leave_type: 'Casual',
          allocated: 8,
          used: 4,
          remaining: 4,
          pending: 0,
        },
      ],
      totals: {
        allocated: 36,
        used: 15,
        remaining: 21,
      },
      totals_complete: true,
      unavailable_types: [],
    },
    history: {
      limit: 10,
      items: [
        {
          leave_type: 'Annual',
          start_date: '2026-09-04',
          end_date: '2026-09-07',
          days: 4,
          status: 'approved',
        },
        {
          leave_type: 'Casual',
          start_date: '2026-07-15',
          end_date: '2026-07-16',
          days: 2,
          status: 'rejected',
        },
      ],
    },
  },
  {
    summary: {
      employee_code: '1004',
      name: 'Sara Khan',
      first_name: 'Sara',
    },
    profile: {
      employee_code: '1004',
      name: 'Sara Khan',
      department: 'Design Systems',
      designation: 'Lead Product Designer',
      manager_name: 'Priya Sharma',
      join_date: '2023-01-09',
      location: 'London',
    },
    balance: {
      year: 2026,
      items: [
        {
          leave_type: 'Annual',
          allocated: 18,
          used: 18,
          remaining: 0,
          pending: 0,
        },
        {
          leave_type: 'Sick',
          allocated: 10,
          used: 1,
          remaining: 9,
          pending: 0,
        },
        {
          leave_type: 'Casual',
          allocated: 8,
          used: 2,
          remaining: 6,
          pending: 0,
        },
      ],
      totals: {
        allocated: 36,
        used: 21,
        remaining: 15,
      },
      totals_complete: true,
      unavailable_types: [],
    },
    history: {
      limit: 10,
      items: [
        {
          leave_type: 'Annual',
          start_date: '2026-10-01',
          end_date: '2026-10-10',
          days: 10,
          status: 'approved',
        },
        {
          leave_type: 'Sick',
          start_date: '2026-05-12',
          end_date: '2026-05-12',
          days: 1,
          status: 'approved',
        },
      ],
    },
  },
  {
    summary: {
      employee_code: '1005',
      name: 'Daniel Lee',
      first_name: 'Daniel',
    },
    profile: {
      employee_code: '1005',
      name: 'Daniel Lee',
      department: 'Customer Operations',
      designation: 'Operations Specialist',
      manager_name: 'Alex Morgan',
      join_date: '2026-11-02',
      location: 'Toronto',
    },
    balance: {
      year: 2026,
      items: [
        {
          leave_type: 'Annual',
          allocated: 4,
          used: 0,
          remaining: 4,
          pending: 0,
        },
        {
          leave_type: 'Sick',
          allocated: 3,
          used: 0,
          remaining: 3,
          pending: 0,
        },
        {
          leave_type: 'Casual',
          allocated: 2,
          used: 0,
          remaining: 2,
          pending: 0,
        },
      ],
      totals: {
        allocated: 9,
        used: 0,
        remaining: 9,
      },
      totals_complete: true,
      unavailable_types: [],
    },
    history: {
      limit: 10,
      items: [],
    },
  },
  {
    summary: {
      employee_code: '1009',
      name: 'Arjun Mehta',
      first_name: 'Arjun',
    },
    profile: {
      employee_code: '1009',
      name: 'Arjun Mehta',
      department: 'Security & Compliance',
      designation: 'Security Analyst',
      manager_name: 'Priya Sharma',
      join_date: '2024-04-15',
      location: 'Austin',
    },
    balance: {
      year: 2026,
      items: [
        {
          leave_type: 'Annual',
          allocated: 18,
          used: 4,
          remaining: 14,
          pending: 0,
        },
        {
          leave_type: 'Sick',
          allocated: 10,
          used: 0,
          remaining: 10,
          pending: 0,
        },
      ],
      totals: null,
      totals_complete: false,
      unavailable_types: ['Casual'],
    },
    history: {
      limit: 10,
      items: [
        {
          leave_type: 'Annual',
          start_date: '2026-06-15',
          end_date: '2026-06-18',
          days: 4,
          status: 'approved',
        },
      ],
    },
  },
];

export const MOCK_LOGIN_OPTIONS: LoginOption[] = MOCK_EMPLOYEES.map((emp) => ({
  employee_code: emp.summary.employee_code,
  name: emp.summary.name,
}));

export const CASUAL_POLICY: PolicyData = {
  sections: [
    {
      section_id: 'CASUAL_QUOTA',
      title: 'Casual leave entitlement',
      content:
        'Each full-time employee receives 8 days of Casual leave per leave year. Casual leave may be taken for up to 3 consecutive days at a time.',
      version: '1.0',
      effective_from: '2026-01-01',
    },
  ],
};
