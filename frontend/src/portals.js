// The design has six portals; the server has four roles. Laboratory/Hospital staff are both the "staff" role
// (told apart by the organisation type chosen at registration); both administrator portals are the "admin" role.
export const PORTALS = [
  { key: 'patient', role: 'patient', icon: '♡', title: 'Patient Portal', desc: 'Medical records, appointments and consent controls.', q: '' },
  { key: 'doctor', role: 'doctor', icon: '✚', title: 'Doctor Portal', desc: 'Consultations, patient records and availability.', q: '' },
  { key: 'laboratory', role: 'staff', icon: '⚗', title: 'Laboratory Staff', desc: 'Patient verification, report uploads and consent.', q: '?type=laboratory' },
  { key: 'hospital', role: 'staff', icon: '▣', title: 'Hospital Staff', desc: 'Patient identification and document workflows.', q: '?type=hospital' },
  { key: 'hospital-admin', role: 'admin', icon: '⌂', title: 'Hospital Administrator', desc: 'Verify doctors and staff, manage users and reports.', q: '?view=hospital' },
  { key: 'security-admin', role: 'admin', icon: '⬡', title: 'Security Administrator', desc: 'Monitor risk, alerts, audit logs and integrity.', q: '?view=security' },
]
export const ROLE_META = {
  patient: { icon: '♡', label: 'Patient' },
  doctor: { icon: '✚', label: 'Doctor' },
  staff: { icon: '▣', label: 'Hospital / Laboratory Staff' },
  admin: { icon: '⬡', label: 'Administrator' },
}
// laboratory-type staff vs hospital-type staff, from the organisation type stored in the profile
export const staffFlavor = (user) => ((user && user.profile && user.profile.org_type) === 'hospital' ? 'hospital' : 'laboratory')
export const FLAVOR_LABEL = { laboratory: 'Laboratory Staff', hospital: 'Hospital Staff' }
export const portalLabel = (user) => user.role === 'staff' ? FLAVOR_LABEL[staffFlavor(user)] : { patient: 'Patient', doctor: 'Doctor', admin: 'Administrator' }[user.role]
