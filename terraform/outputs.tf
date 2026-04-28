output "master_ip" {
  value = google_compute_instance.k8s_master.network_interface[0].access_config[0].nat_ip
}

output "worker1_ip" {
  value = google_compute_instance.k8s_worker_1.network_interface[0].access_config[0].nat_ip
}

output "worker2_ip" {
  value = google_compute_instance.k8s_worker_2.network_interface[0].access_config[0].nat_ip
}