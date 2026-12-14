import pygame as pg

import config
from track import Node, Track


class RailwayNetwork:
    def __init__(self):
        self.nodes = {}
        self.tracks = {}
        self.adjacency = {}
        self.next_node_id = 1
        self.next_track_id = 1

    def add_node(self, position):
        node = Node(self.next_node_id, pg.Vector2(position))
        self.nodes[node.id] = node
        self.adjacency[node.id] = []
        self.next_node_id += 1
        return node

    def add_track(self, start_node_id, end_node_id, control_points=None):
        if start_node_id == end_node_id:
            return None
        start_node = self.nodes[start_node_id]
        end_node = self.nodes[end_node_id]
        track = Track(self.next_track_id, start_node, end_node, control_points)
        if track.length < config.TRACK_MIN_LENGTH:
            return None
        self.tracks[track.id] = track
        self.adjacency[start_node_id].append(track.id)
        self.adjacency[end_node_id].append(track.id)
        self.next_track_id += 1
        return track

    def get_connected_tracks(self, node_id):
        return [self.tracks[track_id] for track_id in self.adjacency[node_id]]

    def find_node_at(self, screen_pos, camera, radius):
        closest_node = None
        closest_distance = radius
        screen_pos = pg.Vector2(screen_pos)
        for node in self.nodes.values():
            node_screen = camera.world_to_screen(node.position)
            distance = node_screen.distance_to(screen_pos)
            if distance <= closest_distance:
                closest_node = node
                closest_distance = distance
        return closest_node

    def draw(self, screen, camera):
        for track in self.tracks.values():
            track.draw(screen, camera)
