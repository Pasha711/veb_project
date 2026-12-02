from rest_framework import serializers

from .models import FlavorNote, Origin, Tea


class OriginSerializer(serializers.ModelSerializer):
    class Meta:
        model = Origin
        fields = ('id', 'country', 'region', 'description')


class FlavorNoteSerializer(serializers.ModelSerializer):
    class Meta:
        model = FlavorNote
        fields = ('id', 'name')


class TeaSerializer(serializers.ModelSerializer):
    tea_type_display = serializers.CharField(source='get_tea_type_display', read_only=True)
    processing_display = serializers.CharField(source='get_processing_display', read_only=True)
    fermentation_display = serializers.CharField(source='get_fermentation_display', read_only=True)
    origin_name = serializers.StringRelatedField(source='origin')
    flavor_notes = serializers.SlugRelatedField(
        many=True, slug_field='name', queryset=FlavorNote.objects.all(), required=False,
    )

    class Meta:
        model = Tea
        fields = (
            'id', 'name', 'description',
            'tea_type', 'tea_type_display',
            'origin', 'origin_name',
            'processing', 'processing_display',
            'fermentation', 'fermentation_display',
            'flavor_notes', 'weight_grams', 'price', 'stock', 'in_stock',
            'popularity', 'is_active',
        )
        read_only_fields = ('popularity',)


class OriginDetailSerializer(OriginSerializer):
    teas = serializers.SerializerMethodField()

    class Meta(OriginSerializer.Meta):
        fields = OriginSerializer.Meta.fields + ('teas',)

    def get_teas(self, origin):
        teas = (origin.teas.filter(is_active=True)
                .select_related('origin')
                .prefetch_related('flavor_notes')
                .order_by('-popularity', 'name'))
        return TeaSerializer(teas, many=True, context=self.context).data
