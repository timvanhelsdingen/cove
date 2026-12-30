#!/usr/bin/perl
# Generate the Graphite palette from Cove's bundled WhiteSur vector theme.
use strict;
use MIME::Base64;
use File::Temp qw(tempfile);
sub grey_png {
    my ($file,$path)=tempfile(UNLINK=>1);
    print $file decode_base64(shift) or die $!;
    close $file or die $!;
    open my $png,'-|','magick',"png:$path",'-colorspace','Gray','png:-' or die $!;
    local $/;
    my $bytes=<$png>;
    close $png or die "Cannot convert embedded PNG";
    unlink $path;
    return encode_base64($bytes,'');
}
use warnings;
use File::Find;
use File::Copy qw(copy);
use File::Spec;

my ($source, $target, $mark) = @ARGV;
die "Expected WhiteSur, new theme directory and Cove mark" unless
    -f "$source/index.theme" && -f $mark && !-e $target;
mkdir $target or die $!;
sub grey {
    my $hex = shift;
    $hex =~ s/(.)/$1$1/g if length($hex) <= 4;
    my ($r,$g,$b) = map { hex($_) } substr($hex,0,6) =~ /(..)/g;
    my $v = int(0.299*$r + 0.587*$g + 0.114*$b + 0.5);
    return '#' . (sprintf('%02x',$v) x 3) . substr($hex,6);
}
sub vector {
    my ($src,$dst) = @_;
    open my $in, '<', $src or die $!;
    local $/;
    my $data = <$in>;
    $data =~ s{(data:image/png;base64,)([a-z0-9+/=\s]+)}{$1 . grey_png($2)}ige;
    # Only replace paint declarations. Gradient IDs and references stay intact.
    $data =~ s{((?:fill|stroke|stop-color|flood-color|color|lighting-color)\s*(?:=\s*["']|:)\s*)\#([a-f0-9]{8}|[a-f0-9]{6}|[a-f0-9]{4}|[a-f0-9]{3})\b}{$1 . grey($2)}ige;
    $data =~ s{\brgb\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\)}{grey(sprintf('%02x%02x%02x',$1,$2,$3))}ige;
    $data =~ s/^Name=WhiteSur \(Cove\)$/Name=Cove Graphite/m;
    $data =~ s/^Comment=MacOSX style icon theme for linux[.]$/Comment=Greyscale WhiteSur icons for Cove/m;
    open my $out, '>', $dst or die $!;
    print $out $data or die $!;
    close $out or die $!;
}
find({no_chdir=>1,wanted=>sub {
    my $src=$File::Find::name;
    return if $src eq $source;
    my $dst="$target/".File::Spec->abs2rel($src,$source);
    if (-l $src) { symlink(readlink($src),$dst) or die $! }
    elsif (-d $src) { mkdir $dst or die $! }
    elsif ($src =~ /(?:[.]svg|index[.]theme)$/) { vector($src,$dst) }
    else { copy($src,$dst) or die $! }
}},$source);
my $apps="$target/apps/scalable";
vector($mark,"$apps/cove-arch.svg");
symlink('battlenet.svg',"$apps/battlenet-proton.svg") or die $!;
open my $notes, '>>', "$target/Cove-notes.txt" or die $!;
print $notes "\nCove Graphite, 2026-12-30. Grayscale SVG palette, Cove mark and Battle.net alias. See themes/graphite.pl.\n";
